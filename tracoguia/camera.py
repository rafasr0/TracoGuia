"""Órbita em torno do centro do manequim, com perspectiva e desprojeção do arraste."""
from functools import lru_cache
from math import cos, radians, sin

from . import body3d, clothes3d


@lru_cache(maxsize=16)
def _extent(items, shape=(0, 0, 0), proportions=()):
    # O enquadramento não muda ao alternar roupa ou partes visíveis.
    p = dict(items)
    mesh = (body3d.build(p, shape=shape, proportions=proportions)
            + clothes3d.build(p, 4, 4, shape, proportions))
    return tuple(v for part in mesh for ring in part["rings"] for v in ring) + tuple(p.values())


class Camera:
    distance = 1450.0

    def __init__(self, points, yaw=0, pitch=0, frame=None, table=None, floor=None,
                 extent=None, width=600, orthographic=False):
        self.orthographic = orthographic
        a, b = radians(yaw), radians(pitch)
        self.ca, self.sa = cos(a), sin(a)
        self.cb, self.sb = cos(b), sin(b)
        self.scale = 1.0
        # Enquadramento uniforme. A câmera fica congelada durante cada arraste.
        data = extent if extent is not None else _extent(tuple((k, tuple(v)) for k, v in points.items()))
        if table is not None and floor is not None:
            data += tuple(body3d.table_bounds(table, floor))
        coords = [self.project(v) for v in data]
        left, right = min(v[0] for v in coords), max(v[0] for v in coords)
        top, base = min(v[1] for v in coords), max(v[1] for v in coords)
        self.scale = min(1 + .35 * self.sb ** 2, (width - 35) / (right - left + 1), 800 / (base - top + 1))
        # Ao agachar, preservar a referência dos pés também na tela. O quadro
        # só abre ou desliza se a nova silhueta deixar de caber na câmera.
        scale, ox, oy = frame or (self.scale, 0, 0)
        self.scale = min(self.scale, scale)
        hx, hy = (width / 2 - 15) / self.scale, 403 / self.scale
        self.ox = max(right - 300 - hx, min(left - 300 + hx, ox))
        self.oy = max(base - 420 - hy, min(top - 420 + hy, oy))
        self.bounds = (300 + (left - 300 - self.ox) * self.scale,
                       420 + (top - 420 - self.oy) * self.scale,
                       300 + (right - 300 - self.ox) * self.scale,
                       420 + (base - 420 - self.oy) * self.scale)

    ox = oy = 0.0

    def framing(self):
        return [self.scale, self.ox, self.oy]

    def project(self, point):
        x, y, z = point
        x -= 300
        y -= 420
        forward = x * self.sa + z * self.ca
        depth = forward * self.cb - y * self.sb
        s = 1. if self.orthographic else self.distance / max(25.0, self.distance - depth)
        u = (x * self.ca - z * self.sa) * s
        v = (y * self.cb + forward * self.sb) * s
        return 300 + self.scale * (u - self.ox), 420 + self.scale * (v - self.oy), depth

    def unproject(self, x, y, depth):
        s = 1. if self.orthographic else (self.distance - depth) / self.distance
        u = ((x - 300) / self.scale + self.ox) * s
        v = ((y - 420) / self.scale + self.oy) * s
        fwd = v * self.sb + depth * self.cb
        return (300 + u * self.ca + fwd * self.sa, 420 + v * self.cb - depth * self.sb,
                -u * self.sa + fwd * self.ca)
