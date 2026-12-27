"""Ajusta os comprimentos no espaço local, antes da escala global e da câmera."""

from math import dist, hypot, sqrt

from . import rig3d
from .rig3d import _add, _mul, _sub


LIMITS = {
    "shoulders": (65, 145), "hips": (65, 145),
    "torso": (70, 135), "neck": (65, 155), "head": (60, 180),
    "upper_arm": (60, 150), "forearm": (60, 150), "hand": (65, 145),
    "thigh": (60, 150), "shin": (60, 150), "foot": (65, 145),
}
_TOL = 1e-7


def _valid(values):
    return isinstance(values, dict) and all(
        type(values.get(key, 100)) is int and low <= values.get(key, 100) <= high
        for key, (low, high) in LIMITS.items())


def _head_span(values):
    # O ponto é o centro da cabeça. A distância inclui o raio e a parte exposta
    # do pescoço, que precisam responder a controles independentes.
    return 50 * values.get("head", 100) + 23 * values.get("neck", 100)


def _follow(origin, start, end, scale):
    """Preserva a direção de um segmento livre, inclusive numa pose assimétrica."""
    if origin == start and scale == 1:
        return end
    return _add(origin, _mul(_sub(end, start), scale))


def _pelvis_shift(old, pose, supports):
    """Deslocamento vertical comum que melhor conserva a flexão dos dois joelhos."""
    # O alcance de cada apoio é uma casca esférica. Intersectá-la com a
    # vertical do quadril ou ombro dá um ou dois intervalos de alturas.
    low, high = rig3d._LIMITS[1]
    ranges = [(low - min(v[1] for v in pose.values()), high - max(v[1] for v in pose.values()))]
    weight = weighted_gap = weighted_error = 0.
    for (root, joint, end, _), (a, b, _, _) in supports:
        dx, gap, dz = _sub(old[end], pose[root])
        horizontal = dx * dx + dz * dz
        if hypot(dx, dz) > a + b + _TOL:
            return None
        far = sqrt(max(0., (a + b)**2 - horizontal))
        near = sqrt(max(0., (a - b)**2 - horizontal))
        choices = ((gap - far, gap - near), (gap + near, gap + far))
        if root.endswith("_hip"):
            # A lei dos cossenos dá o alcance de cada perna com a mesma flexão.
            u = rig3d._unit(_sub(old[joint], old[root]))
            v = rig3d._unit(_sub(old[end], old[joint]))
            span2 = a*a + b*b + 2*a*b*rig3d._dot(u, v)
            if a*b > _TOL:
                weight += 1 / (a*b)
                weighted_gap += gap / (a*b)
                weighted_error += (gap*gap + horizontal - span2) / (a*b)
            old_gap = old[end][1] - old[root][1]
            # Impede uma solução onde o quadril saltaria para o outro lado do pé.
            choices = (choices[int(old_gap < 0)],)
        ranges = [(max(l, start), min(h, stop))
                  for l, h in ranges for start, stop in choices
                  if max(l, start) <= min(h, stop) + _TOL]
        if not ranges:
            return None
    # Conservar a média dos cossenos dos dois joelhos permite voltar à altura
    # inicial mesmo quando cada perna tinha uma flexão diferente.
    aim = 0.
    if weight:
        center = weighted_gap / weight
        radius = sqrt(max(0., center*center - weighted_error / weight))
        aim = center - radius if center >= 0 else center + radius
    return min((max(l, min(h, aim)) for l, h in ranges), key=lambda d: abs(d - aim))


def resize(points, previous, desired, pin_feet=True, pin_hands=()):
    """Retorna uma nova pose ou None se a medida for incompatível com os apoios.

    Os dois dicionários representam estados completos. Ausência equivale a 100%.
    Um pulso fixo conserva também a ponta da mão, salvo ao alterar a própria mão.
    O tamanho do pé é a extensão no chão, sem mudar a altura da ponta.
    """
    if not rig3d.valid(points) or not _valid(previous) or not _valid(desired):
        return None
    p = {key: tuple(v) for key, v in points.items()}
    ratio = {k: desired.get(k, 100) / previous.get(k, 100) for k in LIMITS}
    if all(r == 1 for r in ratio.values()):
        return p

    # O tronco cresce a partir da pélvis. O centro dos ombros acompanha a
    # base do pescoço, mesmo quando os ombros estão inclinados.
    q = {"pelvis": p["pelvis"]}
    for key in ("waist", "chest", "neck"):
        q[key] = _follow(p["pelvis"], p["pelvis"], p[key], ratio["torso"])
    q["head"] = _follow(q["neck"], p["neck"], p["head"], _head_span(desired) / _head_span(previous))
    for name, anchor in (("shoulder", "neck"), ("hip", "pelvis")):
        left, right = "l_" + name, "r_" + name
        shift = _sub(q[anchor], p[anchor])
        delta = _mul(_sub(p[right], p[left]), (ratio[name + "s"] - 1) / 2)
        q[left] = _add(p[left], _sub(shift, delta))
        q[right] = _add(p[right], _add(shift, delta))

    feet = rig3d.foot_sides(pin_feet)
    supports = []
    for chain in rig3d._CHAINS:
        root, joint, end, tip = chain
        leg = root.endswith("_hip")
        first = ratio["thigh" if leg else "upper_arm"]
        second = ratio["shin" if leg else "forearm"]
        fixed = root[:2] in (feet if leg else pin_hands)
        if fixed:
            a, b, axis, hint = rig3d._hinge(p, chain)
            supports.append((chain, (a * first, b * second, axis, hint)))
        else:
            q[joint] = _follow(q[root], p[root], p[joint], first)
            q[end] = _follow(q[joint], p[joint], p[end], second)

    if pin_feet and any(ratio[k] != 1 for k in ("thigh", "shin", "hips")):
        dy = _pelvis_shift(p, q, supports)
        if dy is None:
            return None
        q = {k: (x, y + dy, z) for k, (x, y, z) in q.items()}

    for (root, joint, end, _), hinge in supports:
        a, b, axis, _ = hinge
        q[end] = p[end]
        chord = _sub(q[end], q[root])
        reach = hypot(*chord)
        if reach > a + b + _TOL or reach < abs(a - b) - _TOL:
            return None
        if q[root] == p[root] and a == dist(p[root], p[joint]) and b == dist(p[joint], p[end]):
            q[joint] = p[joint]
        else:
            q[joint] = rig3d._bend(q[root], rig3d._unit(chord, axis), reach, hinge)
            # Em poses livres quase coincidentes o erro na divisão pelo alcance
            # pode ser maior que o tolerável. Nunca aceite uma medida diferente.
            if (abs(dist(q[root], q[joint]) - a) > _TOL
                    or abs(dist(q[joint], q[end]) - b) > _TOL):
                return None

    for _, _, end, tip in rig3d._CHAINS:
        foot = tip.endswith("_foot")
        q[tip] = _follow(q[end], p[end], p[tip], ratio["foot" if foot else "hand"])
        if foot and ratio["foot"] != 1:
            x, _, z = q[tip]
            q[tip] = (x, q[end][1] + (p[tip][1] - p[end][1]), z)
    return q if rig3d.valid(q) else None
