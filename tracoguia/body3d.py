"""Volumes do manequim em coordenadas de cena. X à direita, Y abaixo, Z à frente."""

from math import cos, sin, sqrt, tau


X = (1.0, 0.0, 0.0)
Y = (0.0, 1.0, 0.0)
Z = (0.0, 0.0, 1.0)
_CIRCLE = tuple((cos(tau * i / 16), sin(tau * i / 16)) for i in range(16))


def add(a, b):
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def mul(v, k):
    return v[0] * k, v[1] * k, v[2] * k


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def length(v):
    return sqrt(dot(v, v))


def unit(v, fallback=Y):
    size = length(v)
    return mul(v, 1.0 / size) if size > 1e-8 else fallback


def offset(origin, axis, distance):
    return add(origin, mul(axis, distance))


def mix(a, b, t):
    return offset(a, sub(b, a), t)


def frame(down, right=X):
    """Base ortonormal com prioridade ao eixo longitudinal, mesmo em dobra extrema."""
    down = unit(down)
    front = cross(right, down)
    if length(front) < 1e-7:
        front = cross(X if abs(down[0]) < .9 else Y, down)
    front = unit(front, Z)
    return cross(down, front), down, front


def ring(center, right, front, rx, rz):
    """Anel sem duplicar o primeiro ponto. Os índices 0, 4, 8 e 12 são os eixos."""
    return [offset(offset(center, right, rx * u), front, rz * v)
            for u, v in _CIRCLE]


def _across(points, joint, along):
    vector = sub(points["r_" + joint], points["l_" + joint])
    right = unit(vector, X)
    # A inclinação dos ombros e a da bacia são independentes.
    down = offset(along, right, -dot(along, right))
    if length(down) < 1e-7:
        down = cross(Z if abs(right[2]) < .9 else X, right)
    return frame(down, right)


def torso_sections(points):
    """Seções compartilhadas com a roupa, da base do pescoço até a bacia."""
    neck, chest, waist, pelvis = (points[k] for k in ("neck", "chest", "waist", "pelvis"))
    sx, sy, sz = _across(points, "shoulder", sub(chest, neck))
    hx, hy, hz = _across(points, "hip", sub(pelvis, waist))
    wx, _, wz = frame(unit(add(sy, hy), sy), unit(add(sx, hx), sx))
    shoulder = mix(points["l_shoulder"], points["r_shoulder"], .5)
    hips = mix(points["l_hip"], points["r_hip"], .5)
    s = max(.7, min(1.16, length(sub(points["r_shoulder"], points["l_shoulder"])) / 170))
    h = max(.7, min(1.16, length(sub(points["r_hip"], points["l_hip"])) / 104))
    collar = mix(offset(shoulder, sy, -31), neck, .34)
    base = mix(pelvis, hips, .7)
    return [
        (collar, sx, sz, 24, 21),
        (offset(shoulder, sy, -17), sx, sz, 65 * s, 31),
        (offset(shoulder, sy, 4), sx, sz, 85 * s, 41),
        (chest, sx, sz, 72 * s, 52),
        (mix(chest, waist, .48), wx, wz, 64 * s, 46),
        (waist, wx, wz, 26 * (s + h), 39),
        (mix(waist, base, .54), hx, hz, 71 * h, 50),
        (offset(base, hz, -5), hx, hz, 52 * h + 29, 55),
        (offset(offset(base, hy, 28), hz, -6), hx, hz, 62 * h, 42),
        (offset(base, hy, 42), hx, hz, 24 * h, 27),
    ]


def _piece(name, rings, hoops=(), axes=()):
    lines = [rings[i] + [rings[i][0]] for i in hoops]
    lines.extend([row[i] for row in rings] for i in axes)
    return {"name": name, "rings": rings, "lines": lines}


def _head(points, sections):
    center = points["head"]
    _, sx, sz, _, _ = sections[0]
    # A nuca se projeta atrás do centro da cabeça.
    right, down, front = frame(offset(sub(points["neck"], center), sz, 14), sx)
    profile = (
        (-54, -3, 8, 10), (-47, -3, 26, 29), (-31, -3, 39, 43),
        (-12, -2, 43, 46), (2, 0, 41, 42), (14, 2, 39, 39),
        (27, 7, 34, 32), (43, 13, 22, 22), (53, 21, 8, 10),
    )
    rings = [ring(offset(offset(center, down, y), front, z), right, front, rx, rz)
             for y, z, rx, rz in profile]
    rings[5][4] = offset(rings[5][4], front, 6)
    return _piece("head", rings, (4,), (4,))


def _neck(points, sections):
    base, right, front, _, _ = sections[0]
    top = mix(points["head"], points["neck"], .44)
    end = mix(base, sections[2][0], .35)
    x, _, z = frame(sub(end, top), right)
    return _piece("neck", [
        ring(top, x, z, 16, 17),
        ring(end, right, front, 19, 20),
    ])


# Fração do osso, raio transversal, profundidade. As seções excedentes
# arredondam as articulações sem deixar buracos ao dobrar joelhos e cotovelos.
_UPPER = ((-.16, 7, 8), (-.07, 19, 19), (.12, 22, 22),
          (.46, 20, 21), (1.06, 13, 13))
_FORE = ((-.10, 8, 9), (.04, 15, 16), (.26, 17, 18), (1.04, 9.5, 8))
_THIGH = ((-.13, 19, 21), (.02, 31, 34), (.22, 34, 37),
          (.64, 26, 29), (1.05, 17, 18))
_SHIN = ((-.09, 13, 14), (.02, 20, 22), (.27, 21, 23),
         (.69, 14, 14), (1.04, 12, 13))


def _limb(name, a, b, front, profile):
    right, down, facing = frame(sub(b, a), cross(sub(b, a), front))
    span = max(1.0, length(sub(b, a)))
    rings = []
    for t, width, depth in profile:
        center = offset(a, down, span * t)
        if profile is _SHIN and t == .27:
            center = offset(center, facing, -5)
        rings.append(ring(center, right, facing, width, depth))
    return _piece(name, rings, (2,))


def _hand(prefix, wrist, fingers):
    # A palma não deve rolar quando o tronco gira sobre as mãos apoiadas.
    v = sub(fingers, wrist)
    x, down, z = frame(v, X)
    span = max(1.0, length(v))
    rings = [ring(offset(wrist, down, span * t), x, z, rx, rz)
             for t, rx, rz in ((-.04, 9, 8), (.39, 14, 8), (.67, 12, 6), (1, 5, 3))]
    thumb = 0 if prefix == "l_" else 8
    for i, extension in ((1, 4), (2, 3)):
        rings[i][thumb] = offset(rings[i][thumb], x, extension if thumb == 0 else -extension)
    return _piece(prefix + "hand", rings, (1,))


def _foot(prefix, ankle, toe):
    # O pé é modelado do calcanhar aos dedos, com a canela entrando no segundo anel.
    # A sola depende só dos dois controles do pé, mesmo ao dobrar o joelho.
    down = Y
    heel = offset(ankle, down, 24)
    heading = unit(sub(toe, heel), Z)
    width, _, up = frame(heading, cross(down, heading))
    rings = [
        ring(offset(heel, heading, -14), width, up, 9, 12),
        ring(offset(ankle, down, 19), width, up, 14, 23),
        ring(offset(mix(ankle, toe, .43), down, 11), width, up, 15, 15),
        ring(offset(mix(ankle, toe, .80), down, 3), width, up, 18, 11),
        ring(toe, width, up, 11, 6),
    ]
    return _piece(prefix + "foot", rings, (3,))


def table_point(table, u, v, height):
    x, _, z, angle = table
    c, s = cos(angle), sin(angle)
    return x + c * u - s * v, height, z + s * u + c * v


def table_bounds(table, floor):
    for y in (table[1], max(table[1] + 10, floor)):
        for u in (-166, 166):
            for v in (-14, 130):
                yield table_point(table, u, v, y)


def build(points, parts=None):
    """Monta exclusivamente os volumes visíveis, sem projetá-los na câmera."""
    sections = torso_sections(points)
    pieces = []
    if parts is None or "head" in parts:
        pieces.append(_head(points, sections))
    if parts is None or "torso" in parts:
        pieces.append(_neck(points, sections))
        pieces.append(_piece("torso", [ring(*section) for section in sections],
                             (3, 5, 7), (4, 12)))
    for prefix in ("l_", "r_"):
        if parts is None or prefix + "arm" in parts:
            a, b, c, tip = (points[prefix + k] for k in ("shoulder", "elbow", "wrist", "hand"))
            front = sections[2][2]
            pieces.extend((_limb(prefix + "upper_arm", a, b, front, _UPPER),
                           _limb(prefix + "forearm", b, c, front, _FORE),
                           _hand(prefix, c, tip)))
        if parts is None or prefix + "leg" in parts:
            a, b, c, tip = (points[prefix + k] for k in ("hip", "knee", "ankle", "foot"))
            front = sections[7][2]
            pieces.extend((_limb(prefix + "thigh", a, b, front, _THIGH),
                           _limb(prefix + "shin", b, c, front, _SHIN),
                           _foot(prefix, c, tip)))
    return pieces
