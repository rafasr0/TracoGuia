"""Referencial compartilhado pela câmera, pelo piso e pelas colisões."""
from math import cos, radians, sin

FLOOR = 803.


class Transform:
    def __init__(self, item, floor=FLOOR):
        t = radians(item["turn"])
        self.c, self.s = cos(t), sin(t)
        self.x, self.z = 300 + item["x"], item["z"]
        self.scale = item.get("scale", 100) / 100
        self.shape = tuple(item.get(k, 0) for k in ("base", "fat", "muscle"))
        self.proportions = tuple(sorted(item.get("proportions", {}).items()))
        # O pivô é a projeção da origem do corpo no plano de apoio.
        self.dy = floor - item["floor_level"] * self.scale - item["y"]
        self.local_floor = item["floor_level"] + item["y"] / self.scale

    def world(self, point):
        x, y, z = point
        x, z = (x - 300) * self.scale, z * self.scale
        return self.x + self.c*x + self.s*z, y * self.scale + self.dy, self.z - self.s*x + self.c*z

    def local(self, point):
        x, y, z = point
        x, z = (x - self.x) / self.scale, (z - self.z) / self.scale
        return 300 + self.c*x - self.s*z, (y - self.dy) / self.scale, self.s*x + self.c*z
