"""Corpos independentes em coordenadas locais, uma câmera e um plano de chão."""
from math import cos, hypot, isfinite, radians, sin

from . import body3d, floor3d, proportions, render3d
from .camera import Camera, _extent


WIDTH, FLOOR = 960, 803.
LIMITS = {"x": (-2000, 2000), "y": (-800, 800), "z": (-2000, 2000), "turn": (-180, 180)}
# (mínimo, máximo, valor de referência). Arquivos antigos omitem esses campos.
TRAITS = {"scale": (25, 200, 100), "base": (0, 2, 0),
          "fat": (-100, 100, 0), "muscle": (-100, 100, 0)}
MEASURES = {**proportions.LIMITS, "chest": (65, 145), "waist": (60, 150),
            "arm_width": (65, 145), "leg_width": (65, 145)}
FIELDS = ("points", "parts", "top", "bottom", "pin_feet", "pin_hands",
          "floor_level", "table", "show_table")


def model(config, index=0):
    data = {key: config[key] for key in FIELDS if key in config}
    data["name"] = config.get("name", "Manequim %d" % (index + 1))
    for field in LIMITS:
        data[field] = config.get(field, 0)
    data.update({key: config[key] for key in TRAITS if key in config})
    if config.get("pins"):
        data["pins"] = list(config["pins"])
    if config.get("proportions"):
        data["proportions"] = dict(config["proportions"])
    if "floor_level" not in data:
        data["floor_level"] = floor3d.ground_y(data["points"], data.get("proportions", {}).get("foot", 100) / 100)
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
        pins = item.get("pins", [])
        if (not isinstance(pins, list) or len(pins) > len(item["points"])
                or any(not isinstance(k, str) or k not in item["points"] for k in pins)
                or len(pins) != len(set(pins))):
            return False
        measures = item.get("proportions", {})
        if not isinstance(measures, dict):
            return False
        for key, value in measures.items():
            if key not in MEASURES or type(value) is not int:
                return False
            low, high = MEASURES[key]
            if not low <= value <= high:
                return False
        for key, (lo, hi, default) in TRAITS.items():
            v = item.get(key, default)
            if type(v) is not int or not lo <= v <= hi:
                return False
        for key, (lo, hi) in LIMITS.items():
            v = item.get(key)
            if type(v) not in (int, float) or not lo <= v <= hi or not isfinite(v):
                return False
    return True


def width(models):
    # O primeiro ajuste corporal de um estudo individual preserva o enquadramento vertical.
    return WIDTH if len(models) > 1 or any(models[0][key] != 0 for key in LIMITS) else 600


def needs_scene(models):
    return (width(models) == WIDTH or bool(models[0].get("proportions"))
            or any(models[0].get(key, default) != default for key, (_, _, default) in TRAITS.items()))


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
    # Nome e travas também persistem no estudo individual. Não mudam a projeção.
    if needs_scene(models) or models[0].get("pins") or models[0]["name"] != "Manequim 1":
        data["scene"] = dict(models=models, active=active)
    return data


def place_new(models, yaw, scale=100):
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
                if all(hypot(x - m["x"], z - m["z"]) >= 1.38 * (scale + m.get("scale", 100))
                       for m in models):
                    return x, z
    return 0, 0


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


class WorldCamera(Camera):
    """Normaliza a cena inteira, nunca cada corpo, antes da perspectiva."""
    def __init__(self, models, transforms, yaw, pitch, frame):
        data = []
        for m, transform in zip(models, transforms):
            coords = _extent(tuple((k, tuple(v)) for k, v in m["points"].items()),
                             transform.shape, transform.proportions)
            data.extend(map(transform.world, coords))
            if "table" in m:
                bottom = transform.local_floor
                data.extend(map(transform.world, body3d.table_bounds(m["table"], bottom)))
        # Uma distância segura inclusive com a câmera atrás de figuras afastadas.
        radius = max(hypot(x - 300, y - 420, z) for x, y, z in data)
        self.factor = min(1., 820 / max(1., radius))
        super().__init__(None, yaw, pitch, frame, extent=data, width=width(models))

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
        self.floor = FLOOR if width(models) == WIDTH else models[0]["floor_level"]
        transforms = [Transform(m, self.floor) for m in models]
        self.camera = camera or WorldCamera(models, transforms, yaw, pitch, frame)
        self.views = [LocalView(self.camera, t) for t in transforms]

    def paint(self, painter, models, shaded, wire, show_floor):
        if show_floor:
            feet = []
            radius = 530
            for m, view in zip(models, self.views):
                for foot in floor3d._feet(m["points"], m.get("proportions", {}).get("foot", 100) / 100):
                    rings = [[view.transform.world(v) for v in row] for row in foot]
                    feet.append((rings, view.transform.scale))
                    x, _, z = rings[0][0]
                    radius = max(radius, hypot(x - 300, z) + 285)
            radius = min(radius, 940 / self.camera.factor)
            floor3d.draw_common(painter, self.camera, self.floor, feet, radius)
        for m, view in zip(models, self.views):
            visible = m.get("show_table", True) if shaded else "table" in m["parts"]
            if "table" in m and visible:
                floor3d.draw_table(painter, m["points"], view, m["table"], view.transform.local_floor)
        render3d.draw_scene(painter, models, self.views, shaded=shaded, wire=wire)


def draw(painter, settings, shaded=False):
    scene = settings["scene"]
    models = scene["models"]
    view = View(models, settings["yaw"], settings["pitch"], settings.get("frame"))
    painter.save()
    try:
        painter.translate((width(models) - 600) / 2, 0)
        view.paint(painter, models, shaded, False, "floor" in settings["parts"])
    finally:
        painter.restore()
