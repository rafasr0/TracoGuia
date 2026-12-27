"""Manequim 2D. Os lados indicam a posição na tela, não a do modelo."""

from math import atan2, cos, hypot, isfinite, sin, sqrt


WIDTH, HEIGHT = 600, 840
PRESETS = ("Em pé", "Passo", "Ação", "Sentada", "Aceno")
_SPINE = ("head", "neck", "chest", "waist", "pelvis")
_ARM = ("shoulder", "elbow", "wrist", "hand")
_LEG = ("hip", "knee", "ankle", "foot")
_SIDES = ("l_", "r_")
_EPS = 1e-8

LABELS = dict(zip(_SPINE, ("Cabeça", "Pescoço", "Tórax", "Cintura", "Pélvis")))
for side, suffix in zip(_SIDES, ("esquerda", "direita")):
    for joint, label in zip(_ARM + _LEG, ("Ombro", "Cotovelo", "Pulso", "Mão",
                                         "Quadril", "Joelho", "Tornozelo", "Pé")):
        direction = suffix if joint == "hand" else suffix[:-1] + "o"
        LABELS[side + joint] = f"{label} {direction}"


def _pose(spine, left_arm, left_leg, right_arm=None, right_leg=None):
    def opposite(chain):
        return tuple((WIDTH - x, y) for x, y in chain)

    points = dict(zip(_SPINE, spine))
    for side, arm, leg in (("l_", left_arm, left_leg),
                           ("r_", right_arm or opposite(left_arm), right_leg or opposite(left_leg))):
        points.update((side + k, xy) for k, xy in zip(_ARM + _LEG, arm + leg))
    return points


_POSES = (
    _pose(((300, 95), (300, 168), (300, 248), (300, 350), (300, 413)),
          ((215, 189), (181, 313), (160, 425), (149, 483)),
          ((248, 416), (229, 590), (215, 756), (166, 797))),
    _pose(((323, 103), (314, 175), (305, 255), (291, 354), (289, 418)),
          ((232, 189), (143, 282), (120, 394), (113, 452)),
          ((239, 413), (202, 584), (95, 712), (140, 758)),
          ((395, 207), (423, 331), (517, 394), (564, 429)),
          ((340, 424), (424, 577), (466, 738), (525, 765))),
    _pose(((347, 172), (329, 243), (306, 318), (276, 416), (258, 477)),
          ((238, 238), (118, 284), (98, 172), (94, 113)),
          ((205, 464), (115, 615), (64, 774), (127, 788)),
          ((410, 288), (498, 202), (545, 97), (568, 43)),
          ((306, 491), (473, 544), (410, 695), (466, 727))),
    _pose(((257, 193), (239, 264), (230, 344), (220, 446), (231, 508)),
          ((150, 275), (104, 395), (151, 499), (171, 554)),
          ((189, 518), (315, 579), (282, 743), (341, 770)),
          ((320, 288), (377, 403), (418, 489), (472, 512)),
          ((274, 505), (428, 553), (411, 719), (469, 747))),
    _pose(((283, 98), (299, 169), (300, 249), (300, 351), (302, 414)),
          ((216, 204), (126, 296), (211, 372), (266, 394)),
          ((250, 417), (231, 591), (217, 757), (168, 798)),
          ((382, 181), (488, 253), (515, 142), (515, 83))),
)


def preset(index=0):
    """Cada chamada cria um dicionário independente de pontos imutáveis."""
    return _POSES[index].copy()


def valid(points):
    """Valida também pares desserializados como listas. Aceita pontos coincidentes."""
    return (isinstance(points, dict) and points.keys() == LABELS.keys()
            and all(isinstance(p, (tuple, list)) and len(p) == 2
                    and all(type(v) in (float, int) and 0 <= v <= limit and isfinite(v)
                            for v, limit in zip(p, (WIDTH, HEIGHT))) for p in points.values()))


# Folga para os volumes em torno de cada ponto, especialmente o topo da cabeça.
_MARGINS = {
    "head": (62, 72), "neck": (29, 28), "chest": (82, 80),
    "waist": (56, 31), "pelvis": (72, 42), "shoulder": (28, 28),
    "elbow": (22, 22), "wrist": (15, 15), "hand": (16, 16),
    "hip": (35, 35), "knee": (27, 27), "ankle": (17, 17), "foot": (16, 16),
}


def _bounds(key, original):
    # Uma pose importada rente à borda nunca deve saltar no início do arraste.
    mx, my = _MARGINS[key.split("_")[-1]]
    x, y = original
    return min(mx, x), max(WIDTH - mx, x), min(my, y), max(HEIGHT - my, y)


def _translate(p, keys, dx, dy):
    for k in keys:
        x, y = p[k]
        left, right, top, bottom = _bounds(k, p[k])
        dx = max(left - x, min(right - x, dx))
        dy = max(top - y, min(bottom - y, dy))
    return {k: (p[k][0] + dx, p[k][1] + dy) for k in keys}


def _bounded(p, solve):
    """Limita o gesto inteiro, sem encurtar os ossos quando um ponto sai da tela."""
    def fits(candidate):
        for key, (x, y) in candidate.items():
            l, r, t, b = _bounds(key, p[key])
            if not (l <= x <= r and t <= y <= b):
                return False
        return True

    end = solve(1.0)
    if fits(end):
        return end
    lo, hi, best = 0.0, 1.0, {}
    for _ in range(18):
        mid = (lo + hi) / 2
        candidate = solve(mid)
        if fits(candidate):
            lo, best = mid, candidate
        else:
            hi = mid
    return best


def _rotate(p, pivot, keys, x, y):
    cx, cy = p[pivot]
    ax, ay = p[keys[0]][0] - cx, p[keys[0]][1] - cy
    bx, by = x - cx, y - cy
    if min(hypot(ax, ay), hypot(bx, by)) < _EPS:
        return {}
    angle = atan2(ax * by - ay * bx, ax * bx + ay * by)

    def solve(t):
        c, s = cos(angle * t), sin(angle * t)
        result = {}
        for key in keys:
            dx, dy = p[key][0] - cx, p[key][1] - cy
            result[key] = (cx + c * dx - s * dy, cy + s * dx + c * dy)
        return result

    return _bounded(p, solve)


def _ik(p, chain, x, y):
    """Pulso ou tornozelo: interseção de dois círculos com lado de dobra estável."""
    base, joint, end, tip = chain
    cx, cy = p[base]
    jx, jy = p[joint]
    ex, ey = p[end]
    tx, ty = p[tip]
    a, b = hypot(jx - cx, jy - cy), hypot(ex - jx, ey - jy)
    if a + b < _EPS:
        return {}

    # Preserva o lado da dobra inicial, inclusive ao cruzar a linha dos ombros.
    cross = (ex - cx) * (jy - cy) - (ey - cy) * (jx - cx)
    if hypot(ex - cx, ey - cy) < _EPS:
        # Membro já dobrado sobre si mesmo: prefira a solução mais próxima.
        cross = (x - cx) * (jy - cy) - (y - cy) * (jx - cx)
    if abs(cross) < _EPS:
        cross = 1 if base.startswith("l_") else -1
    sign = 1 if cross > 0 else -1

    def solve(t):
        dx, dy = ex + t * (x - ex) - cx, ey + t * (y - ey) - cy
        length = hypot(dx, dy)
        reach = max(abs(a - b), min(a + b, length))
        if reach < _EPS:
            return {joint: (jx, jy), end: (cx, cy), tip: (tx + cx - ex, ty + cy - ey)}
        if length < _EPS:
            # No pivô, encolhe até o limite mantendo a direção original.
            dx, dy = ex - cx, ey - cy
            length = hypot(dx, dy)
            if length < _EPS:
                return {}
        ux, uy = dx / length, dy / length
        if reach == a + b:
            along = a
        elif reach == abs(a - b):
            along = a if a > b else -a
        else:
            along = (a * a - b * b + reach * reach) / (2 * reach)
        normal = sign * sqrt(max(0.0, a * a - along * along))
        px, py = cx + ux * reach, cy + uy * reach
        return {joint: (cx + ux * along - uy * normal, cy + uy * along + ux * normal),
                end: (px, py), tip: (tx + px - ex, ty + py - ey)}

    return _bounded(p, solve)


def move(points, key, x, y, locked=True):
    """Calcula a pose a partir do instantâneo do início do arraste, sem alterá-lo."""
    p = {k: tuple(pair) for k, pair in points.items()}
    px, py = p[key]
    if (x == px and y == py) or not (isfinite(x) and isfinite(y)):
        return p
    dx, dy = x - px, y - py
    if not locked:
        changes = _translate(p, (key,), dx, dy)
    elif key == "head":
        changes = _rotate(p, "neck", ("head",), x, y)
    elif key in _SPINE:
        keys = list(_SPINE[:_SPINE.index(key) + 1])
        if key != "neck":
            keys.extend(side + k for side in _SIDES for k in _ARM)
        if key == "pelvis":
            keys.extend(side + k for side in _SIDES for k in _LEG)
        changes = _translate(p, keys, dx, dy)
    else:
        side, part = key[:2], key[2:]
        chain = tuple(side + k for k in (_ARM if part in _ARM else _LEG))
        i = chain.index(key)
        if i == 0:
            changes = _translate(p, chain, dx, dy)
        elif i == 2:
            changes = _ik(p, chain, x, y)
        else:
            changes = _rotate(p, chain[i - 1], chain[i:], x, y)
    p.update(changes)
    return p
