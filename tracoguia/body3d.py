"""Volumes do manequim em coordenadas de cena. X à direita, Y abaixo, Z à frente."""

from functools import lru_cache
from math import cos, hypot, sin, sqrt, tau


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


def _gain(shape, male, female, lean, full, light, strong):
    """Variações dos raios em unidades do manequim. Cada controle tem dois extremos."""
    base, fat, muscle = shape
    return ((0, male, female)[base]
            + (fat * (full if fat >= 0 else lean) + muscle * (strong if muscle >= 0 else light)) / 100)


# Uma linha por seção, na ordem da gola à base da bacia. Os dois vetores
# controlam largura e profundidade independentemente. O abdômen cresce mais
# para a frente e o quadril ganha volume também nas costas.
_TORSO = (
    ((3, -2, 2, 5, 2, 6), (2, -1, 2, 5, 1, 5)),
    ((7, -5, 3, 8, 4, 11), (4, -2, 3, 10, 3, 9)),
    ((8, -6, 3, 11, 4, 14), (5, -2, 4, 15, 4, 12)),
    ((10, -4, 7, 24, 6, 20), (3, 5, 7, 21, 4, 13)),
    ((6, -7, 8, 31, 4, 12), (3, -1, 7, 27, 3, 8)),
    ((6, -7, 7, 50, 3, 8), (4, -3, 6, 45, 3, 5)),
    ((0, 6, 9, 33, 3, 7), (2, 2, 7, 33, 3, 5)),
    ((-4, 10, 6, 18, 3, 8), (-2, 6, 6, 21, 3, 8)),
    ((-3, 10, 5, 21, 3, 6), (-1, 6, 6, 17, 3, 7)),
    ((0, 2, 2, 6, 1, 3), (0, 2, 2, 7, 1, 3)),
)


def torso_sections(points, shape=(0, 0, 0), proportions=()):
    """Seções compartilhadas com a roupa, da base do pescoço até a bacia."""
    ratios = dict(proportions)
    neck, chest, waist, pelvis = (points[k] for k in ("neck", "chest", "waist", "pelvis"))
    sx, sy, sz = _across(points, "shoulder", sub(chest, neck))
    hx, hy, hz = _across(points, "hip", sub(pelvis, waist))
    wx, _, wz = frame(unit(add(sy, hy), sy), unit(add(sx, hx), sx))
    shoulder = mix(points["l_shoulder"], points["r_shoulder"], .5)
    hips = mix(points["l_hip"], points["r_hip"], .5)
    # As articulações já foram afastadas. Recupere a largura do molde antes
    # de limitar os eixos, para a cintura não herdar os ajustes das extremidades.
    shoulders = ratios.get("shoulders", 100) / 100
    hips_ratio = ratios.get("hips", 100) / 100
    s = length(sub(points["r_shoulder"], points["l_shoulder"])) / 170
    h = length(sub(points["r_hip"], points["l_hip"])) / 104
    s = max(.7, min(1.16, s / shoulders))
    h = max(.7, min(1.16, h / hips_ratio))
    collar = mix(offset(shoulder, sy, -31), neck, .34)
    base = mix(pelvis, hips, .7)
    sections = [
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
    if any(shape):
        depth_shift = (0, 0, 0, _gain(shape, 0, 4, 1, 4, 0, 3),
                       _gain(shape, 0, 1, 1, 8, 0, 1),
                       _gain(shape, 0, 0, 2, 15, 0, 0),
                       _gain(shape, 0, -1, 1, 8, 0, 0),
                       _gain(shape, 0, -3, -1, -3, -1, -3),
                       _gain(shape, 0, -3, -1, -4, -1, -3), 0)
        scales = (1, s, s, s, s, .5 * (s + h), h, h, h, h)
        for i, (side, depth) in enumerate(_TORSO):
            origin, right, front, rx, rz = sections[i]
            origin = offset(origin, front, depth_shift[i])
            rx += scales[i] * _gain(shape, *side)
            if i == 2:
                # A escápula precisa alcançar a articulação nos perfis mais finos.
                rx = max(rx, 80 * s)
            sections[i] = (origin, right, front, rx, rz + _gain(shape, *depth))
    chest_ratio = ratios.get("chest", 100) / 100
    waist_ratio = ratios.get("waist", 100) / 100
    # O contorno entre dois controles interpola as alterações dos raios.
    if (shoulders, chest_ratio, waist_ratio, hips_ratio) != (1, 1, 1, 1):
        changes = (1, shoulders, shoulders, chest_ratio,
                   .52 * chest_ratio + .48 * waist_ratio, waist_ratio,
                   .46 * waist_ratio + .54 * hips_ratio, hips_ratio, hips_ratio, hips_ratio)
        for i, (origin, right, front, rx, rz) in enumerate(sections):
            # A meia largura externa da bacia inclui a espessura do osso
            # da coxa. Mover a articulação preserva essa margem.
            radius = rx + 52*h*(hips_ratio - 1) if i == 7 else rx * changes[i]
            sections[i] = origin, right, front, radius, rz
    return sections


def _piece(name, rings, hoops=(), axes=()):
    lines = [rings[i] + [rings[i][0]] for i in hoops]
    lines.extend([row[i] for row in rings] for i in axes)
    return {"name": name, "rings": rings, "lines": lines}


def _head(points, sections, size):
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
    if size != 1:
        rings = [[mix(center, v, size) for v in row] for row in rings]
    return _piece("head", rings, (4,), (4,))


def _neck(points, sections, head_size, neck_length):
    base, right, front, rx, rz = sections[0]
    # O anel de cima permanece dentro da cabeça mesmo em pescoços longos.
    top = mix(points["head"], points["neck"], .44 * min(1., head_size / neck_length))
    taper = min(1., head_size)
    end = mix(base, sections[2][0], .35)
    x, _, z = frame(sub(end, top), right)
    return _piece("neck", [
        ring(top, x, z, (16 + .6*(rx - 24)) * taper, (17 + .6*(rz - 21)) * taper),
        ring(end, right, front, rx - 5, rz - 1),
    ])


# Fração do osso, raio transversal, profundidade. As seções excedentes
# arredondam as articulações sem deixar buracos ao dobrar joelhos e cotovelos.
_UPPER = ((-.16, 7, 8), (-.07, 19, 19), (.12, 22, 22),
          (.46, 20, 21), (1.06, 13, 13))
# Antebraço e palma se encontram no eixo do pulso. Estender um além
# do outro perfuraria o piso ao dobrar o pulso e travaria os dedos.
_FORE = ((-.10, 8, 9), (.04, 15, 16), (.26, 17, 18), (1., 9.5, 8))
_THIGH = ((-.13, 19, 21), (.02, 31, 34), (.22, 34, 37),
          (.64, 26, 29), (1.05, 17, 18))
_SHIN = ((-.09, 13, 14), (.02, 20, 22), (.27, 21, 23),
         (.69, 14, 14), (1.04, 12, 13))


# Variação transversal de cada volume ao longo do osso. As roupas consultam
# a mesma curva entre articulações. O punho e o tornozelo permanecem fixos.
_GIRTH = {
    'upper_arm': ((-.16, (1, -1, 1, 4, 1, 5)),
                  (-.07, (3, -1, 2, 7, 2, 10)),
                  (.12, (4, -3, 3, 10, 3, 14)),
                  (.46, (3, -2, 4, 11, 4, 15)),
                  (1.06, (1, -1, 1, 4, 1, 3))),
    'forearm': ((-.1, (1, 0, 1, 3, 1, 3)),
                (.04, (1, -1, 2, 5, 1, 4)),
                (.26, (2, -1, 2, 7, 3, 10)),
                (1.04, (0, 0, 0, 0, 0, 0))),
    'thigh': ((-.13, (0, 3, 2, 8, 2, 5)),
              (.02, (-1, 6, 5, 16, 3, 8)),
              (.22, (0, 6, 6, 16, 5, 13)),
              (.64, (1, 3, 4, 12, 4, 10)),
              (1.05, (1, 0, 2, 4, 1, 3))),
    'shin': ((-.09, (0, 0, 1, 3, 1, 2)),
             (.02, (1, 0, 2, 5, 1, 3)),
             (.27, (2, 1, 4, 9, 3, 10)),
             (.69, (1, 0, 2, 4, 1, 4)),
             (1.04, (0, 0, 0, 0, 0, 0))),
}


def girth(shape, part, t):
    curve = _GIRTH[part]
    a, start = curve[0]
    if t <= a:
        return _gain(shape, *start)
    for b, end in curve[1:]:
        if t <= b:
            return (_gain(shape, *start) * (b-t) + _gain(shape, *end) * (t-a)) / (b-a)
        a, start = b, end
    return _gain(shape, *start)


def _limb(name, a, b, basis, profile, shape, size):
    # Nas pernas use o eixo lateral dos quadris. A frente do tronco
    # inclinado não deve rolar a canela parada contra o chão.
    lateral = basis if profile is _THIGH or profile is _SHIN else cross(sub(b, a), basis)
    right, down, facing = frame(sub(b, a), lateral)
    span = max(1.0, length(sub(b, a)))
    rings = []
    part = name[2:]
    for t, width, depth in profile:
        center = offset(a, down, span * t)
        if profile is _SHIN and t == .27:
            center = offset(center, facing, -5)
        if any(shape):
            delta = girth(shape, part, t)
            width += delta
            depth += delta
        rings.append(ring(center, right, facing, width * size, depth * size))
    # A massa muscular se concentra no ventre do músculo, não na articulação.
    # Interpolar os anéis vizinhos evita qualquer salto ao sair de zero.
    if shape[2] > 0:
        i, amount, bias = {
            'upper_arm': (4, 4., 2.5), 'forearm': (3, 2., -.5),
            'thigh': (3, 3., 1.5), 'shin': (3, 2., -1.5),
        }[part]
        factor = shape[2] / 100 * size
        volume = []
        for (u, v), start, end in zip(_CIRCLE, rings[i-1], rings[i]):
            mid = offset(mix(start, end, .36), right, amount * factor * u)
            volume.append(offset(mid, facing, (amount * v + bias) * factor))
        rings.insert(i, volume)
    return _piece(name, rings, (2,))


def _horizontal(axis, size):
    """Expande no plano de apoio sem mudar a altura dos pontos de contato."""
    return axis[0] * size, axis[1], axis[2] * size


def _hand(prefix, wrist, fingers, size=1.):
    # A palma não deve rolar quando o tronco gira sobre as mãos apoiadas.
    v = sub(fingers, wrist)
    x, down, z = frame(v, X)
    x, z = _horizontal(x, size), _horizontal(z, size)
    span = max(1.0, length(v))
    rings = [ring(offset(wrist, down, span * t), x, z, rx, rz)
             for t, rx, rz in ((0., 9, 8), (.39, 14, 8), (.67, 12, 6), (1, 5, 3))]
    thumb = 0 if prefix == "l_" else 8
    for i, extension in ((1, 4), (2, 3)):
        rings[i][thumb] = offset(rings[i][thumb], x, extension if thumb == 0 else -extension)
    return _piece(prefix + "hand", rings, (1,))


# Fração até a ponta, deslocamento vertical e longitudinal, raios do anel.
# A malha visível e a verificação do piso compartilham as mesmas seções.
_FOOT = ((0., 24., -14., 9., 12.), (0., 19., 0., 14., 23.),
         (.43, 11., 0., 15., 15.), (.80, 3., 0., 18., 11.), (1., 0., 0., 11., 6.))


def foot_pads(ankle, toe, size):
    """Alturas do calcanhar e do antepé sem criar os 80 vértices a cada amostra."""
    dx, dy, dz = sub(toe, ankle)
    span = hypot(dx, dz) / size
    length = hypot(span, dy - 24.)
    # O eixo da largura é horizontal. A altura extrema é a do centro
    # mais a projeção vertical do raio no plano longitudinal do pé.
    slope, vertical = ((dy - 24.) / length, span / length) if length > 1.e-8 else (0., 1.)
    levels = [ankle[1] + t*dy + y + z*slope + depth*vertical
              for t, y, z, _, depth in _FOOT]
    return max(levels[:2]), max(levels[2:])


@lru_cache(maxsize=128)
def flat_foot(length, size):
    """Desnível, alcance horizontal e altura da sola de um pé apoiado."""
    lo, hi = 0., min(length, 52.)
    for _ in range(25):
        y = (lo + hi) / 2
        span = sqrt(max(0., length*length - y*y))
        heel, ball = foot_pads((0., 0., 0.), (0., y, span), size)
        if heel > ball:
            lo = y
        else:
            hi = y
    if span < 1. or abs(heel - ball) > 1.e-4:
        return None
    return y, span, max(heel, ball)


def _foot(prefix, ankle, toe, size=1.):
    # O pé é modelado do calcanhar aos dedos, com a canela entrando no segundo anel.
    # A sola depende só dos dois controles do pé, mesmo ao dobrar o joelho.
    if size != 1.:
        # O esqueleto já escalou a ponta em XZ. Forme os anéis com a inclinação
        # original e escale o pé inteiro no plano do piso, inclusive o calcanhar.
        reference = add(ankle, _horizontal(sub(toe, ankle), 1. / size))
        base = _foot(prefix, ankle, reference)
        rings = [[add(ankle, _horizontal(sub(v, ankle), size)) for v in row] for row in base["rings"]]
        return _piece(prefix + "foot", rings, (3,))
    down = Y
    heel = offset(ankle, down, 24)
    heading = unit(sub(toe, heel), Z)
    width, _, up = frame(heading, cross(down, heading))
    rings = [ring(offset(offset(mix(ankle, toe, t), down, y), heading, z), width, up, rx, ry)
             for t, y, z, rx, ry in _FOOT]
    return _piece(prefix + "foot", rings, (3,))


def foot_mesh(points, side, size=1.):
    """Quando a canela se recolhe, o calcanhar sobe e o peito do pé apoia."""
    knee, ankle, toe = (points[side+k] for k in ("knee", "ankle", "foot"))
    foot = _foot(side, ankle, toe, size)
    shin = unit(sub(ankle, knee))
    direction = unit(sub(toe, ankle))
    # A transição acompanha a canela. Evite mudar o volume ao alternar
    # o modo do editor, inclinar a câmera ou tocar o chão.
    clearance = foot["rings"][1][12][1] - foot["rings"][0][12][1]
    fold = min(1., clearance / 5., direction[1] / .2,
               (-shin[2] - .58) / .32, (-direction[2] - .36) / .38,
               (dot(shin, direction) - .38) / .36)
    if fold <= 0.:
        return foot
    dx, _, dz = sub(toe, ankle)
    horizontal = (dx, 0., dz)
    width = unit(cross(Y, horizontal), X)
    # Desloque o contato sob o tornozelo até o peito do pé. Conserve a
    # altura inferior dos anéis de apoio usada por foot_pads e pela grade.
    for i, (top_t, bottom_t, top_y, radius) in enumerate(
            ((-.07, -.06, -12., 11.), (.18, .40, -19., 15.), (.52, .58, 4., 16.))):
        row = foot["rings"][i]
        top = offset(offset(ankle, horizontal, top_t), Y, top_y)
        base = offset(ankle, horizontal, bottom_t)
        bottom = (base[0], ankle[1]+13. if i == 0 else row[12][1], base[2])
        for j, (c, s) in enumerate(_CIRCLE):
            vertex = offset(mix(bottom, top, (1.+s)*.5), width, c*radius*size)
            row[j] = mix(row[j], vertex, fold)
    return foot


def leg_bottom(points, side, shape, width):
    """Contato da coxa e da canela com o piso, incluindo o volume do joelho."""
    a, b, c = (points[side+k] for k in ("hip", "knee", "ankle"))
    right = unit(sub(points["r_hip"], points["l_hip"]), X)
    return _leg_bottom(side, tuple(a), tuple(b), tuple(c), right, shape, width)


@lru_cache(maxsize=256)
def _leg_bottom(side, a, b, c, right, shape, width):
    thigh = _limb(side+"thigh", a, b, right, _THIGH, shape, width)
    shin = _limb(side+"shin", b, c, right, _SHIN, shape, width)
    return max(pt[1] for part in (thigh, shin) for row in part["rings"] for pt in row)


def table_point(table, u, v, height):
    x, _, z, angle = table
    c, s = cos(angle), sin(angle)
    return x + c * u - s * v, height, z + s * u + c * v


def table_bounds(table, floor):
    for y in (table[1], max(table[1] + 10, floor)):
        for u in (-166, 166):
            for v in (-14, 130):
                yield table_point(table, u, v, y)


def build(points, parts=None, shape=(0, 0, 0), proportions=()):
    """Monta exclusivamente os volumes visíveis, sem projetá-los na câmera."""
    ratios = dict(proportions)
    sections = torso_sections(points, shape, ratios)
    head = ratios.get("head", 100) / 100
    arm = ratios.get("arm_width", 100) / 100
    leg = ratios.get("leg_width", 100) / 100
    pieces = []
    if parts is None or "head" in parts:
        pieces.append(_head(points, sections, head))
    if parts is None or "torso" in parts:
        pieces.append(_neck(points, sections, head, ratios.get("neck", 100) / 100))
        pieces.append(_piece("torso", [ring(*section) for section in sections],
                             (3, 5, 7), (4, 12)))
    for prefix in ("l_", "r_"):
        if parts is None or prefix + "arm" in parts:
            a, b, c, tip = (points[prefix + k] for k in ("shoulder", "elbow", "wrist", "hand"))
            front = sections[2][2]
            pieces.extend((_limb(prefix + "upper_arm", a, b, front, _UPPER, shape, arm),
                           _limb(prefix + "forearm", b, c, front, _FORE, shape, arm),
                           _hand(prefix, c, tip, ratios.get("hand", 100) / 100)))
        if parts is None or prefix + "leg" in parts:
            a, b, c = (points[prefix + k] for k in ("hip", "knee", "ankle"))
            right = unit(sub(points["r_hip"], points["l_hip"]), X)
            pieces.extend((_limb(prefix + "thigh", a, b, right, _THIGH, shape, leg),
                           _limb(prefix + "shin", b, c, right, _SHIN, shape, leg),
                           foot_mesh(points, prefix, ratios.get("foot", 100) / 100)))
    return pieces
