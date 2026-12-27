"""Manequim articulado. Cada parte é construída entre os marcos da pose."""

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPen, QTransform


# Os vetores são números complexos. Multiplicar por 1j gira um eixo em 90°.
def _unit(v, fallback=1j):
    length = abs(v)
    return v / length if length > 1e-6 else fallback


def _point(v):
    return QPointF(v.real, v.imag)


def _path(start, *steps):
    """Ponto simples para reta, dois para quadrática, três para cúbica."""
    path = QPainterPath(_point(start))
    for step in steps:
        if not isinstance(step, tuple):
            path.lineTo(_point(step))
        elif len(step) == 2:
            path.quadTo(*map(_point, step))
        else:
            path.cubicTo(*map(_point, step))
    return path


def _pen(color, width):
    return QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


class _Sketch:
    def __init__(self, painter):
        self.p = painter
        self.line = _pen("#557fa6", 2.35)
        self.axis = _pen("#7398b8", 1.65)
        self.axis.setDashPattern([4.5, 4])
        self.faint = _pen("#9ebcd2", 1.45)

    def stroke(self, pen, *steps):
        path = _path(*steps)
        self.p.strokePath(path, pen)
        return path

    def oval(self, center, x, y):
        ellipse = QPainterPath()
        ellipse.addEllipse(QPointF(), 1, 1)
        frame = QTransform(x.real, x.imag, y.real, y.imag, center.real, center.imag)
        self.p.strokePath(frame.map(ellipse), self.faint)

    def cover(self, shape):
        # Desenhamos da frente para trás. O recorte impede que as linhas de
        # trás atravessem este volume sem aplicar tinta de fundo à camada.
        outside = QPainterPath(shape)
        outside.addRect(-256, -256, 1112, 1352)
        self.p.setClipPath(outside, Qt.IntersectClip)

    def head(self, center, neck):
        down = _unit(neck - center)
        right = -1j * down

        def q(x, y):
            return center + x * right + y * down

        self.oval(q(0, -12), 42 * right, 42 * down)
        self.stroke(self.axis, q(0, -59), q(0, 59))
        self.stroke(self.axis, q(-47, -3), (q(0, 11), q(47, -3)))
        jaw = self.stroke(
            self.line, q(0, -54),
            (q(31, -54), q(46, -34), q(42, 0)),
            (q(40, 20), q(34, 32), q(11, 50)),
            (q(4, 55), q(-4, 55), q(-11, 50)),
            (q(-34, 32), q(-40, 20), q(-42, 0)),
            (q(-46, -34), q(-31, -54), q(0, -54)))
        self.cover(jaw)

    def torso(self, pts):
        neck, chest, waist, pelvis = (pts[k] for k in ("neck", "chest", "waist", "pelvis"))
        shoulders = pts["r_shoulder"] - pts["l_shoulder"]
        hips = pts["r_hip"] - pts["l_hip"]
        sx = _unit(shoulders, 1)
        hx = _unit(hips, sx)
        wx = _unit(sx + hx, sx)
        sy, hy, wy = 1j * sx, 1j * hx, 1j * wx
        s = min(1.16, max(.7, abs(shoulders) / 170))
        h = min(1.16, max(.7, abs(hips) / 104))
        rib = sx * (72 * s)
        belt = wx * (26 * (s + h))
        base = neck + .55 * (pts["head"] - neck)
        nx = -1j * _unit(neck - pts["head"], sy)
        bottom = pelvis + 43 * hy
        mask = QPainterPath()

        for prefix, side in (("l_", -1), ("r_", 1)):
            shoulder = pts[prefix + "shoulder"]
            hip = pts[prefix + "hip"]
            n = neck + side * 17 * sx - 9 * sy
            top = base + side * 18 * nx
            a = chest + side * rib
            b = waist + side * belt
            c = hip + side * 30 * hx
            edge = self.stroke(
                self.line, top, (n - 7 * sy, n),
                (n + 10 * sy, shoulder - side * 21 * sx - 20 * sy, shoulder - 19 * sy),
                (shoulder + side * 34 * sx, a - 45 * sy, a),
                (a + 40 * sy, b - 28 * wy, b),
                (b + 23 * wy, c - 27 * hy, c))
            lower = self.stroke(self.faint, c, (c + 27 * hy, bottom + side * 31 * hx, bottom))
            edge.connectPath(lower)
            if side < 0:
                mask = edge
            else:
                mask.connectPath(edge.toReversed())
            self.stroke(self.faint, neck + 19 * sy,
                        (neck + 18 * sy + side * 29 * sx, shoulder - 6 * sy))

        self.p.save()
        self.p.setClipPath(mask, Qt.IntersectClip)
        self.oval(chest + 4 * sy, rib, 72 * sy)
        self.oval(waist, belt, 11 * wy)
        self.oval(pelvis - 22 * hy, (abs(hips) / 2 + 22) * hx, 14 * hy)
        self.stroke(self.axis, pts["l_shoulder"], pts["r_shoulder"])
        self.stroke(self.axis, pts["l_hip"], pts["r_hip"])
        self.stroke(self.axis, neck, (neck + 22 * sy, chest - 24 * sy, chest),
                    (chest + 42 * sy, waist - 29 * wy, waist),
                    (waist + 25 * wy, pelvis - 30 * hy, pelvis), bottom)
        self.stroke(self.axis, chest - rib, (chest + 26 * sy, chest + rib))
        self.stroke(self.faint, chest - .9 * rib + 42 * sy,
                    (chest + 9 * sy, chest + .9 * rib + 42 * sy))
        self.p.restore()
        self.cover(mask)

    def segment(self, start, end, side, profile):
        """Volumes fusiformes. As medidas transversais independem da rotação."""
        v = end - start
        if abs(v) < 1:
            return
        d = _unit(v)
        n = -1j * d * side
        r, outer, inner, tip, t = profile

        def q(fraction, width):
            return start + fraction * v + width * n

        # Cada lado tem curvatura própria. As extremidades são meias elipses.
        cap = min(r, .38 * abs(v))
        shape = self.stroke(
            self.line, q(0, r),
            (q(.08, r + 1), q(.55 * t, outer), q(t, outer)),
            (q(t + .24, outer), q(.85, tip - 2), q(1, tip)),
            (q(1, tip) + d * tip, q(1, -tip) + d * tip, q(1, -tip)),
            (q(.81, -tip + 1), q(t + .18, -inner), q(t, -inner)),
            (q(.58 * t, -inner), q(.11, -r + 2), q(0, -r)),
            (q(0, -r) - 1.33 * cap * d, q(0, r) - 1.33 * cap * d, q(0, r)))
        self.oval(start, r * n, cap * d)
        self.oval(q(t, (outer - inner) / 2), (outer + inner) / 2 * n, 5 * d)
        self.stroke(self.axis, start, end)
        self.cover(shape)

    def hand(self, wrist, tip, side):
        v = tip - wrist
        if abs(v) < 1:
            return
        d = _unit(v)
        n = -1j * d * side

        def q(fraction, width):
            return wrist + fraction * v + width * n

        shape = self.stroke(
            self.line, q(0, 9.5), (q(.22, 15), q(.57, 14), q(.82, 10)),
            (q(.98, 6), tip), (q(.99, -7), q(.56, -10)),
            (q(.68, -17), q(.6, -18)), (q(.28, -18), q(.16, -12), q(0, -9.5)))
        self.stroke(self.faint, q(.55, -10), q(.28, -9))
        self.stroke(self.faint, q(.48, -10), (q(.42, 0), q(.52, 13)))
        self.stroke(self.faint, q(.51, 2), q(.95, 2))
        self.oval(wrist, 9.5 * n, 4 * d)
        self.cover(shape)

    def foot(self, knee, ankle, toe, side):
        v = toe - ankle
        if abs(v) < 1:
            return
        d = _unit(v)
        n = -1j * d * side
        shin = _unit(ankle - knee)
        across = -1j * shin * side
        # Em vista frontal a sola encurta e o peito do pé ocupa mais espaço.
        turn = abs((d * shin.conjugate()).imag)
        arch = 13 - 10 * turn
        heel = -13 - 19 * turn

        def q(fraction, width):
            return ankle + fraction * v + width * n

        shape = self.stroke(
            self.line, ankle + 12 * across,
            (q(.34, arch - 3), q(.55, arch), q(.76, arch)),
            (q(.92, arch), toe), (q(1.06, -8), q(.87, -13)),
            (q(.65, heel), q(.31, heel), q(.21, heel)),
            (q(.09, heel), ankle - 12 * across + 13 * shin, ankle - 12 * across))
        self.oval(ankle, 12 * across, 6 * shin)
        self.stroke(self.faint, q(.7, arch), (q(.86, -5), q(.74, .82 * heel)))
        self.stroke(self.axis, ankle, toe)
        self.cover(shape)


def draw(p, points, parts=None):
    """Traça as partes visíveis sem modificar a pose nem a transformação do pintor."""
    pts = {key: complex(*xy) for key, xy in points.items()}
    figure = _Sketch(p)

    def visible(name):
        return parts is None or name in parts

    p.save()
    try:
        for prefix, side in (("r_", 1), ("l_", -1)):
            if visible(prefix + "arm"):
                shoulder, elbow, wrist, hand = (
                    pts[prefix + k] for k in ("shoulder", "elbow", "wrist", "hand"))
                figure.hand(wrist, hand, side)
                figure.segment(elbow, wrist, side, (14, 17, 16, 9.5, .26))
                figure.segment(shoulder, elbow, side, (21, 21, 19, 14, .39))
        if visible("head"):
            figure.head(pts["head"], pts["neck"])
        if visible("torso"):
            figure.torso(pts)
        for prefix, side in (("r_", 1), ("l_", -1)):
            if visible(prefix + "leg"):
                hip, knee, ankle, foot = (
                    pts[prefix + k] for k in ("hip", "knee", "ankle", "foot"))
                figure.foot(knee, ankle, foot, side)
                figure.segment(knee, ankle, side, (20, 21, 20, 12, .28))
                figure.segment(hip, knee, side, (30, 34, 32, 20, .23))
    finally:
        p.restore()
