"""Plano de apoio em coordenadas do mundo, com grade e sombras de contato."""
from functools import lru_cache
from math import atan2, cos, degrees, hypot, sin

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QLinearGradient, QPen, QPolygonF, QRadialGradient, QTransform

from . import body3d


_RADIUS = 510
_STEP = 80


def _feet(points, size=1.):
    for side in ("l_", "r_"):
        yield body3d.foot_mesh(points, side, size)["rings"]


def soles(points, size=1.):
    return tuple(max(v[1] for row in foot for v in row) for foot in _feet(points, size))


def ground_y(points, size=1.):
    """Conserve esta altura durante o arraste. No modelo, Y cresce para baixo."""
    return max(soles(points, size))


def _plane(camera, level):
    # Uma homografia leva cada ponto (x, z) do piso à tela, inclusive nas
    # elipses das sombras. No horizonte o plano degenera em uma reta.
    corners = [(300 + x, z) for x, z in ((-_RADIUS, -_RADIUS), (_RADIUS, -_RADIUS),
                                         (_RADIUS, _RADIUS), (-_RADIUS, _RADIUS))]
    source = QPolygonF([QPointF(x, z) for x, z in corners])
    target = QPolygonF([QPointF(*camera.project((x, level, z))[:2]) for x, z in corners])
    transform = QTransform()
    if QTransform.quadToQuad(source, target, transform) and transform.isInvertible():
        return transform
    return None


def _soft(p, x, z, width, depth, value, alpha, rotation=0):
    """Disco com transição suave até a borda, no plano XZ."""
    p.save()
    try:
        p.translate(x, z)
        p.rotate(rotation)
        p.scale(width, depth)
        fade = QRadialGradient(0, 0, 1)
        for stop, weight in ((0, 1), (.32, .84), (.70, .23), (1, 0)):
            fade.setColorAt(stop, QColor(value, value, value, round(weight * alpha)))
        p.setBrush(fade)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(0, 0), 1, 1)
    finally:
        p.restore()


@lru_cache(maxsize=24)
def _samples(items, shape, measures):
    """O piso usa os mesmos volumes do editor, sem depender da câmera."""
    samples = []
    for part in body3d.build(dict(items), shape=shape, proportions=measures):
        centers, low, width = [], [], 0.
        for row in part["rings"]:
            # A média de vértices opostos acompanha o eixo mesmo nas mãos.
            center = body3d.mix(row[0], row[len(row)//2], .5)
            centers.append(center)
            bottom = max(row, key=lambda pt: pt[1])
            low.append(bottom)
            width = max(width, *(hypot(x-center[0], z-center[2]) for x, _, z in row))
        samples.append((part["name"], centers[0], centers[-1], width, tuple(low)))
    return tuple(samples)


def shadows(points, level, transform=None):
    """Projete uma sombra suave por volume e reforce apenas a área em contato."""
    shape, measures, scale = (0, 0, 0), (), 1.
    if transform:
        shape, measures, scale = transform.shape, transform.proportions, transform.scale
    items = tuple((k, tuple(pt)) for k, pt in points.items())
    for name, a, b, width, low in _samples(items, shape, measures):
        if transform:
            a, b = transform.world(a), transform.world(b)
            low = tuple(map(transform.world, low))
        bottom = max(pt[1] for pt in low)
        if min(a[1], b[1]) - level > width * scale:
            continue
        # A penumbra fica maior e mais clara com a altura. Uma única
        # direção de luz no mundo mantém todas as figuras na mesma cena.
        height = max(0., level - bottom)
        reach = max(height, level - (a[1] + b[1]) / 2 - width * scale)
        dx, dz = b[0] - a[0], b[2] - a[2]
        angle = degrees(atan2(dz, dx))
        radius = (1.45 * width + 12.) * scale + reach * .19
        length = .76 * hypot(dx, dz) + radius
        broad = name in ("head", "torso")
        extremity = name.endswith(("_hand", "_foot"))
        alpha = (36 if broad else 18) / (1. + reach / (135 * scale))
        if extremity:
            alpha += 39. * max(0., 1. - height / (112 * scale))**2
        x = (a[0]+b[0]) / 2 + .11 * reach
        z = (a[2]+b[2]) / 2 - .16 * reach
        yield name, (x, z, length, radius, 53, alpha, angle)
        for x, y, z in low:
            dark = max(0., 1. - abs(level-y) / (28. * scale))
            if dark:
                size = min(53., max(21., 1.27 * width)) * scale
                yield name, (x, z, size * 1.46, size, 36, (46 if extremity else 55) * dark, angle)


def _grid(p, plane, fade, radius):
    # Espessura na prancha, para que linhas distantes não virem uma mancha.
    steps = int(radius // _STEP)
    for d in range(-steps * _STEP, (steps + 1) * _STEP, _STEP):
        strength = 65 * fade * (1 - (d / radius) ** 2)
        for a, b in (((300 + d, -radius), (300 + d, radius)),
                     ((300 - radius, d), (300 + radius, d))):
            start, end = plane.map(QPointF(*a)), plane.map(QPointF(*b))
            ink = QLinearGradient(start, end)
            for pos, opacity in ((0, 0), (.27, .82), (.5, 1), (.73, .82), (1, 0)):
                ink.setColorAt(pos, QColor(106, 106, 106, round(strength * opacity)))
            p.setPen(QPen(ink, 1.12))
            p.drawLine(start, end)


def draw(painter, points, camera, level):
    """Desenha antes da figura, sem deslocar o chão quando ela se move."""
    draw_common(painter, camera, level, shadows(points, level))


def draw_common(painter, camera, level, shades, radius=_RADIUS, shadows_only=False):
    if camera.orthographic and abs(camera.sb) < 1e-8:
        # Visto de frente ou de perfil, o chão se reduz à linha de apoio.
        if shadows_only:
            return
        y = camera.project((300, level, 0))[1]
        painter.save()
        painter.setPen(QPen(QColor(112, 116, 119, 105), 1.))
        painter.drawLine(QPointF(-3000, y), QPointF(3600, y))
        painter.restore()
        return
    plane = _plane(camera, level)
    if plane is None:
        return
    # A grade esmaece perto do horizonte, quando várias linhas coincidem.
    slope = abs(camera.sb + (level - 420) * getattr(camera, "factor", 1.) / camera.distance)
    painter.save()
    try:
        if not shadows_only:
            _grid(painter, plane, min(1, slope / .12), radius)
        painter.setWorldTransform(plane, True)
        if not shadows_only:
            _soft(painter, 300, 0, radius, radius, 119, 39)
        for _, shade in shades:
            _soft(painter, *shade)
    finally:
        painter.restore()


def draw_table(painter, points, camera, table, floor):
    """Referência translúcida na posição de apoio, independente da pose atual."""
    x, y, z, angle = table
    c, s = cos(angle), sin(angle)

    def project(u, v, height):
        world = body3d.table_point(table, u, v, height)
        return QPointF(*camera.project(world)[:2])

    def top(height):
        return [project(u, v, height) for u, v in
                ((-166, -14), (166, -14), (166, 130), (-166, 130))]

    painter.save()
    try:
        cap, rim = top(y), top(y + 10)
        painter.setPen(QPen(QColor(87, 102, 113, 78), 1.35))
        if floor > y + 10:
            for u in (-151, 151):
                for v in (-3, 118):
                    painter.setBrush(QColor(134, 149, 158, 21))
                    painter.drawPolygon(QPolygonF([project(u + dx, v, h) for dx, h in
                                         ((-5, y + 10), (5, y + 10), (5, floor), (-5, floor))]))
        painter.setBrush(QColor(111, 133, 145, 42))
        for i in range(4):
            painter.drawPolygon(QPolygonF([cap[i-1], cap[i], rim[i], rim[i-1]]))
        painter.setPen(QPen(QColor(83, 101, 117, 136), 1.55))
        painter.setBrush(QColor(155, 174, 185, 52))
        painter.drawPolygon(QPolygonF(cap))
        plane = _plane(camera, y)
        if plane is not None:
            painter.setWorldTransform(plane, True)
            painter.translate(x, z)
            painter.rotate(degrees(angle))
            painter.setClipRect(-166, -14, 332, 144, Qt.IntersectClip)
            for side in ("l_", "r_"):
                w, f = points[side + "wrist"], points[side + "hand"]
                height = abs(y - w[1] - 8)
                if height < 45:
                    dx, dz = (f[0] + w[0]) / 2 - x, (f[2] + w[2]) / 2 - z
                    _soft(painter, dx*c + dz*s, dz*c - dx*s, 22, 45,
                          44, 75 * (1 - height / 45))
    finally:
        painter.restore()
