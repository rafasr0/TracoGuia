"""Corpos independentes em coordenadas locais, uma câmera e um plano de chão."""
from math import cos, hypot, isfinite, radians, sin

from . import body3d, floor3d, render3d
from .camera import Camera, _extent


WIDTH, FLOOR = 960, 803.
LIMITS = {"x": (-2000, 2000), "y": (-800, 800), "z": (-2000, 2000), "turn": (-180, 180)}
FIELDS = ("points", "parts", "top", "bottom", "pin_feet", "pin_hands",
          "floor_level", "table", "show_table")


def model(config, index=0):
    data = {key: config[key] for key in FIELDS if key in config}
    data["name"] = config.get("name", "Manequim %d" % (index + 1))
    for field in LIMITS:
        data[field] = config.get(field, 0)
    if "floor_level" not in data:
        data["floor_level"] = floor3d.ground_y(data["points"])
    return data


def valid(scene, check):
    if not isinstance(scene, dict):
        return False
    models, index = scene.get("models"), scene.get("active")
    if not isinstance(models, list) or type(index) is not int or not 0 <= index < len(models):
        return False
    for item in models:
        if not isinstance(item, dict) or "scene" in item or "angle" in item:
            return False
        if not isinstance(item.get("name"), str) or not 1 <= len(item["name"]) <= 60:
            return False
        if "floor_level" not in item or not check(dict(item, yaw=0, pitch=0)):
            return False
        for key, (lo, hi) in LIMITS.items():
            v = item.get(key)
            if type(v) not in (int, float) or not lo <= v <= hi or not isfinite(v):
                return False
    return True


def needs_scene(models):
    return len(models) > 1 or any(models[0][key] != 0 for key in LIMITS)


def sync(scene, config):
    """Atualiza a roupa e partes do selecionado. A grade é comum à cena."""
    models, active = scene["models"][:], scene["active"]
    replacement = {k: v for k, v in models[active].items() if k not in FIELDS}
    replacement.update({k: config[k] for k in FIELDS if k in config})
    models[active] = model(replacement, active)
    floor = "floor" in config["parts"]
    for i, item in enumerate(models):
        if ("floor" in item["parts"]) != floor:
            parts = [part for part in item["parts"] if part != "floor"]
            models[i] = dict(item, parts=parts + (["floor"] if floor else []))
    return dict(active=active, models=models)


def pack(models, active, yaw, pitch, show_floor=True, frame=None):
    data = {k: models[active][k] for k in FIELDS if k in models[active]}
    data.update(yaw=yaw, pitch=pitch)
    if not show_floor:
        data["show_floor"] = False
    if frame is not None:
        data["frame"] = frame
    if needs_scene(models):
        data["scene"] = dict(models=models, active=active)
    return data


def place_new(models, yaw):
    """Procura uma vaga lateral na vista atual, mantendo as outras figuras."""
    a = radians(yaw)
    for n in range(1, 10):
        for k in sorted(range(-n, n + 1), key=abs):
            for j in (n, -n, 0):
                if not j and not k:
                    continue
                x = round(330 * (j * cos(a) + k * sin(a)))
                z = round(330 * (k * cos(a) - j * sin(a)))
                if max(abs(x), abs(z)) > 1950:
                    continue
                if all(hypot(x - m["x"], z - m["z"]) >= 276 for m in models):
                    return x, z
    return 0, 0


class Transform:
    def __init__(self, item):
        t = radians(item["turn"])
        self.c, self.s = cos(t), sin(t)
        self.x, self.z = 300 + item["x"], item["z"]
        self.dy = FLOOR - item["floor_level"] - item["y"]

    def world(self, point):
        x, y, z = point
        x -= 300
        return self.x + self.c*x + self.s*z, y + self.dy, self.z - self.s*x + self.c*z

    def local(self, point):
        x, y, z = point
        x, z = x - self.x, z - self.z
        return 300 + self.c*x - self.s*z, y - self.dy, self.s*x + self.c*z


class WorldCamera(Camera):
    """Normaliza a cena inteira, nunca cada corpo, antes da perspectiva."""
    def __init__(self, models, transforms, yaw, pitch, frame):
        data = []
        for m, transform in zip(models, transforms):
            coords = _extent(tuple((k, tuple(v)) for k, v in m["points"].items()))
            data.extend(map(transform.world, coords))
            if "table" in m:
                bottom = m["floor_level"] + m["y"]
                data.extend(map(transform.world, body3d.table_bounds(m["table"], bottom)))
        # Uma distância segura inclusive com a câmera atrás de figuras afastadas.
        radius = max(hypot(x - 300, y - 420, z) for x, y, z in data)
        self.factor = min(1., 820 / max(1., radius))
        super().__init__(None, yaw, pitch, frame, extent=data, width=WIDTH)

    def project(self, point):
        f = self.factor
        x, y, z = point
        return super().project((300 + (x - 300)*f, 420 + (y - 420)*f, z*f))

    def unproject(self, x, y, depth):
        u, v, w = super().unproject(x, y, depth)
        f = self.factor
        return 300 + (u - 300)/f, 420 + (v - 420)/f, w/f


class LocalView:
    """Aplica a transformação do corpo antes de projetar. Inverte-a para a caneta."""
    def __init__(self, camera, transform):
        self.camera, self.transform = camera, transform

    def project(self, point):
        return self.camera.project(self.transform.world(point))

    def unproject(self, x, y, depth):
        return self.transform.local(self.camera.unproject(x, y, depth))

    def framing(self):
        return self.camera.framing()


class View:
    def __init__(self, models, yaw, pitch, frame=None, camera=None):
        transforms = [Transform(m) for m in models]
        self.camera = camera or WorldCamera(models, transforms, yaw, pitch, frame)
        self.views = [LocalView(self.camera, t) for t in transforms]

    def paint(self, painter, models, shaded, wire, show_floor):
        if show_floor:
            feet = []
            radius = 530
            for m, view in zip(models, self.views):
                for foot in floor3d._feet(m["points"]):
                    rings = [[view.transform.world(v) for v in row] for row in foot]
                    feet.append(rings)
                    x, _, z = rings[0][0]
                    radius = max(radius, hypot(x - 300, z) + 285)
            radius = min(radius, 940 / self.camera.factor)
            floor3d.draw_common(painter, self.camera, FLOOR, feet, radius)
        for m, view in zip(models, self.views):
            visible = m.get("show_table", True) if shaded else "table" in m["parts"]
            if "table" in m and visible:
                floor3d.draw_table(painter, m["points"], view, m["table"], m["floor_level"] + m["y"])
        render3d.draw_scene(painter, models, self.views, shaded=shaded, wire=wire)


def draw(painter, settings, shaded=False):
    scene = settings["scene"]
    models = scene["models"]
    view = View(models, settings["yaw"], settings["pitch"], settings.get("frame"))
    painter.save()
    try:
        painter.translate((WIDTH - 600) / 2, 0)
        view.paint(painter, models, shaded, False, "floor" in settings["parts"])
    finally:
        painter.restore()
