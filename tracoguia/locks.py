"""Travas de articulações em coordenadas locais de um único manequim."""

from math import atan2, dist, hypot, isfinite

from . import rig3d
from .rig3d import _add, _cross, _dot, _mul, _rejection, _spin, _sub, _unit


_EPS = 1e-8
_TIPS = {k for chain in rig3d._CHAINS for k in chain[2:]}


def _turn(center, start, target, other=None):
    """Arco livre numa esfera ou em torno da reta entre duas travas."""
    a, b = _sub(start, center), _sub(target, center)
    if other is not None and dist(center, other) > _EPS:
        axis = _unit(_sub(other, center))
        a, b = _rejection(a, axis), _rejection(b, axis)
        if min(hypot(*a), hypot(*b)) < _EPS:
            return axis, 0.
        return axis, atan2(_dot(axis, _cross(a, b)), _dot(a, b))
    if min(hypot(*a), hypot(*b)) < _EPS:
        return (0., 1., 0.), 0.
    return rig3d._rotation(_unit(a), _unit(b))


def _bridge(p, q, chain):
    """Resolve a articulação intermediária com os dois extremos já escolhidos."""
    root, joint, end, _ = chain
    if q[root] == p[root] and q[end] == p[end]:
        q[joint] = p[joint]
        return True
    hinge = rig3d._hinge(p, chain)
    a, b, direction, _ = hinge
    chord = _sub(q[end], q[root])
    reach = hypot(*chord)
    if reach < abs(a - b) - _EPS or reach > a + b + _EPS:
        return False
    middle = rig3d._bend(q[root], _unit(chord, direction), reach, hinge)
    if abs(dist(middle, q[root]) - a) > _EPS or abs(dist(middle, q[end]) - b) > _EPS:
        return False
    q[joint] = middle
    return True


def _drag_limb(p, key, target, chain, pins):
    """Arraste direto do cotovelo/joelho ou do pulso/tornozelo."""
    root, joint, end, tip = chain
    if key == joint:
        # O pulso travado reduz as posições do cotovelo a um círculo.
        center = p[root]
        other = p[end] if end in pins else None
    elif joint in pins:
        center = p[joint]
        other = p[tip] if tip in pins else None
    else:
        # Só a ponta da mão ou do pé está presa.
        center, other = p[tip], None
    axis, angle = _turn(center, p[key], target, other)
    if not angle:
        return p
    radius = _sub(p[key], center)

    def solve(t):
        q = p.copy()
        q[key] = _add(center, _spin(radius, axis, angle * t))
        if key == joint and end not in pins:
            # O cotovelo guia o antebraço com a ponta dos dedos fixa.
            if not _bridge(p, q, (joint, end, tip, None)):
                return None
        elif key == end:
            if joint not in pins and not _bridge(p, q, chain):
                return None
            if tip not in pins:
                # Um arco do pulso não deve girar a palma junto com o antebraço.
                q[tip] = _add(p[tip], _sub(q[end], p[end]))
        return q

    return rig3d._bounded(solve) or p


def _fit_ends(p, q, pins):
    """Conserva os apoios ao mover o tronco ou o quadril sem esticar ossos."""
    for chain in rig3d._CHAINS:
        root, joint, end, tip = chain
        if joint in pins and q[joint] != p[joint]:
            if abs(dist(q[root], p[joint]) - dist(p[root], p[joint])) > _EPS:
                return None
            q[joint], q[end], q[tip] = p[joint], p[end], p[tip]
        if (end not in pins or q[end] == p[end]) and (tip not in pins or q[tip] == p[tip]):
            continue
        q[end], q[tip] = p[end], p[tip]
        if not _bridge(p, q, chain):
            if end in pins:
                return None
            # Somente a ponta está presa. Quando necessário, a mão ou o pé
            # também gira para que o pulso ou o tornozelo fique ao alcance.
            a, b = dist(p[root], p[joint]), dist(p[joint], p[end])
            span = max(abs(a - b), min(a + b, dist(q[root], p[end])))
            c = dist(p[end], p[tip])
            chord = _sub(p[tip], q[root])
            reach = hypot(*chord)
            if not abs(span - c) <= reach <= span + c:
                return None
            _, _, axis, hint = rig3d._hinge(p, (root, end, tip, None))
            q[end] = rig3d._bend(q[root], _unit(chord, axis), reach, (span, c, axis, hint))
            if abs(dist(q[end], q[tip]) - c) > _EPS or not _bridge(p, q, chain):
                return None
    if any(dist(q[k], p[k]) > _EPS for k in pins):
        return None
    # Elimina o resíduo numérico de uma rotação sobre o eixo de uma trava.
    for k in pins:
        q[k] = p[k]
    return q


def move(points, key, x, y, z, *, locked=True, pin_feet=False, pin_hands=(), pins=()):
    """Mantém as travas explícitas inclusive em modo livre. Conflitos não deformam a pose."""
    fixed = frozenset(pins).intersection(points)
    if locked and pin_feet and key.endswith("_knee") and rig3d.foot_sides(pin_feet) == (key[:2],):
        # Ao dirigir o joelho de apoio, gire a dobra em torno da reta
        # quadril–tornozelo. O próprio tornozelo ainda pode ser reposicionado.
        fixed = fixed.union(rig3d._MEMBERS[key][2:])
    if not fixed:
        return rig3d.move(points, key, x, y, z, locked, pin_feet, pin_hands)
    p = {name: tuple(v) for name, v in points.items()}
    target = (x, y, z)
    if key in fixed or target == p[key] or not all(map(isfinite, target)):
        return p
    if not locked:
        return rig3d.move(p, key, x, y, z, locked=False)
    chain = rig3d._MEMBERS.get(key)
    if chain and key in chain[1:3] and fixed.intersection(chain[1:]):
        return _drag_limb(p, key, target, chain, fixed)

    def ordinary(dest):
        return rig3d.move(p, key, *dest, pin_feet=pin_feet, pin_hands=pin_hands)

    result = ordinary(target)
    if all(result[k] == p[k] for k in fixed):
        return result

    # Se a peça rígida contém um ponto preso, ainda pode girar em torno da
    # reta do pivô até esse ponto. Mais travas incompatíveis impedem o giro.
    blocked = [k for k in p if k in fixed and k not in _TIPS and result[k] != p[k]]
    if blocked:
        if (key not in rig3d._PIVOTS or (pin_feet and key in rig3d._HIPS)
                or (key == "chest" and pin_hands)):
            return p
        pivot, group = rig3d._PIVOTS[key]
        center = p[pivot]
        axis, angle = _turn(center, p[key], target, p[blocked[0]])
        if not angle:
            return p
        hands = rig3d._hand_support(p, pin_hands)
        changes = rig3d._turn(p, center, group, axis, angle, hands=hands)
        q = _fit_ends(p, {**p, **changes}, fixed)
        return q if q and rig3d.valid(q) else p

    # Para alvos fora de alcance, retenha a parte possível do gesto.
    delta = _sub(target, p[key])

    def solve(t):
        q = result.copy() if t == 1 else ordinary(_add(p[key], _mul(delta, t)))
        return _fit_ends(p, q, fixed)

    return rig3d._bounded(solve) or p
