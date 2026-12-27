"""Configuração de um estudo em coordenadas do manequim, independente do tamanho da tela."""
from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPen

from . import clothes, figure, pose, rig, rig3d, render3d, scene3d

PARTS = {"skeleton": "Estrutura simples", "head": "Cabeça", "torso": "Tronco e quadril",
         "l_arm": "Braço esquerdo", "r_arm": "Braço direito",
         "l_leg": "Perna esquerda", "r_leg": "Perna direita"}
BODY = list(PARTS)[1:]
PARTS["floor"] = "Chão em perspectiva"
PARTS["table"] = "Mesa de apoio"
ONE_PIECE = (clothes.TOPS.index("Maiô"), clothes.TOPS.index("Vestido"))


def default():
    return dict(points=rig3d.preset(), yaw=0, pitch=0, parts=BODY.copy(), top=0, bottom=0)


def _framing(frame):
    return (isinstance(frame, list) and len(frame) == 3
            and all(type(v) in (int, float) and -100000 <= v <= 100000 for v in frame)
            and 1e-6 <= frame[0] <= 1.35)


def _supports(c):
    if "support_foot" in c and ("pin_feet" in c or c["support_foot"] not in rig._SIDES):
        return False
    sides = c.get("pin_hands", [])
    if not isinstance(sides, list) or sides not in ([], ["l_"], ["r_"], ["l_", "r_"], ["r_", "l_"]):
        return False
    if type(c.get("show_table", True)) is not bool:
        return False
    if "table" not in c:
        return True
    table = c["table"]
    return (isinstance(table, list) and len(table) == 4
            and all(type(v) in (int, float) and -1500 <= v <= 1500 for v in table)
            and -3.15 <= table[3] <= 3.15)


def valid(c):
    if not isinstance(c, dict):
        return False
    if "scene" in c and ("yaw" not in c or "angle" in c or not scene3d.valid(c["scene"], valid)):
        return False
    if "angle" in c:
        return (type(c["angle"]) is int and 5 <= c["angle"] <= 150
                and type(c.get("strap")) is bool and type(c.get("mirror")) is bool)
    if "yaw" in c:
        coordinates = (rig3d.valid(c.get("points")) and type(c["yaw"]) is int and -180 <= c["yaw"] <= 180
                       and type(c.get("pitch")) is int and -85 <= c["pitch"] <= 85
                       and type(c.get("show_floor", True)) is bool
                       and type(c.get("pin_feet", True)) is bool
                       and _supports(c)
                       and ("frame" not in c or _framing(c["frame"]))
                       and ("floor_level" not in c or (type(c["floor_level"]) in (float, int)
                                                       and -300 <= c["floor_level"] <= 1150)))
    else:
        coordinates = rig.valid(c.get("points"))
    return (coordinates and isinstance(c.get("parts"), list)
            and ("yaw" in c or "floor" not in c["parts"])
            and ("table" not in c["parts"] or ("yaw" in c and "table" in c))
            and len(c["parts"]) <= len(PARTS)
            and all(isinstance(k, str) and k in PARTS for k in c["parts"])
            and type(c.get("top")) is int and 0 <= c["top"] < len(clothes.TOPS)
            and type(c.get("bottom")) is int and 0 <= c["bottom"] < len(clothes.BOTTOMS))


def dimensions(config):
    if "scene" in config:
        return scene3d.width(config["scene"]["models"]), rig.HEIGHT
    return (pose.WIDTH, pose.HEIGHT) if "angle" in config else (rig.WIDTH, rig.HEIGHT)


def skeleton(p, points, head_scale=1.):
    pen = QPen(QColor("#4b7699"), 2.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.save()
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(*points["head"]), 40 * head_scale, 52 * head_scale)
    chains = [
        ["head", "neck", "chest", "waist", "pelvis"],
        ["l_shoulder", "neck", "r_shoulder"], ["l_hip", "pelvis", "r_hip"],
    ]
    for side in ("l_", "r_"):
        for group in (("shoulder", "elbow", "wrist", "hand"), ("hip", "knee", "ankle", "foot")):
            chains.append([side + key for key in group])
    for keys in chains:
        for a, b in zip(keys, keys[1:]):
            p.drawLine(QPointF(*points[a]), QPointF(*points[b]))
    for key, point in points.items():
        if key.endswith(("knee", "elbow", "shoulder", "hip", "wrist", "ankle")):
            p.drawEllipse(QPointF(*point), 7, 7)
    p.restore()


def paint(p, c):
    if "angle" in c:
        pose.paint(p, c["angle"], c["strap"], c["mirror"])
        return
    if "yaw" in c:
        render3d.draw(p, c)
        return
    points, parts = c["points"], set(c["parts"])
    if "skeleton" in parts:
        skeleton(p, points)
    if parts.intersection(BODY):
        figure.draw(p, points, parts)
    if c["top"] or c["bottom"]:
        clothes.draw(p, points, c["top"], c["bottom"])
