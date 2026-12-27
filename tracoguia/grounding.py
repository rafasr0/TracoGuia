"""Apoio dos pés no modo Realista. A sola é medida na própria malha do editor."""
from functools import lru_cache
from math import atan2, cos, dist, hypot, radians, sin, sqrt

from . import anatomy, body3d as v, collision, rig3d


_EPS = 1.e-6
_UPRIGHT = "Não foi possível apoiar os pés nesta posição. Aproxime os tornozelos do quadril."
_PINNED = "%s é um ponto fixo. Solte a trava em Apoios para tentar novamente."
_OBSTACLE = "O apoio causaria uma colisão. Afaste as figuras ou ajuste as pernas."
_DAMAGED = "O pé não tem comprimento suficiente. Use Reparar pose em Ajustes do corpo."


def _pads(ankle, toe, size):
    rings = v._foot("", ankle, toe, size)["rings"]
    return tuple(max(pt[1] for row in rows for pt in row) for rows in (rings[:2], rings[2:]))


@lru_cache(maxsize=128)
def _flat(length, size):
    """Altura da ponta que apoia calcanhar e antepé sem encurtar o pé."""
    lo, hi = 0., min(length, 52.)
    for _ in range(25):
        y = (lo + hi) / 2
        span = sqrt(max(0., length*length - y*y))
        heel, ball = _pads((0., 0., 0.), (0., y, span), size)
        if heel > ball:
            lo = y
        else:
            hi = y
    if span < 1. or abs(heel - ball) > 1.e-4:
        raise ValueError(_DAMAGED)
    return y, span, max(heel, ball)


class _Foot:
    def __init__(self, p, chain, size, floor, front):
        hip, knee, ankle, toe = chain
        self.chain = chain
        a, b = p[ankle], p[toe]
        self.heel, self.ball = _pads(a, b, size)
        self.sole = max(self.heel, self.ball)
        self.floor = floor
        self.sign = -1 if hip.startswith("l_") else 1
        right = (front[2], 0., -front[0])
        axis = v.sub(b, a)
        yaw = self.sign * atan2(v.dot(axis, right), v.dot(axis, front))
        aligned = radians(-15) - _EPS <= yaw <= radians(54) + _EPS
        # Preserve o rumo escolhido pelo artista. Se os dedos estão virados
        # para trás, recupere a direção pelo joelho no referencial da bacia.
        if not aligned or hypot(axis[0], axis[2]) < .45 * v.length(axis):
            thigh = v.sub(p[knee], p[hip])
            opening = self.sign * atan2(v.dot(thigh, right), v.dot(thigh, front))
            yaw = min(radians(32), max(radians(6), opening))
        self.yaw = yaw
        self.forward = v.add(v.mul(front, cos(yaw)), v.mul(right, self.sign * sin(yaw)))
        # A pose inicial tem os dedos ligeiramente abaixo do calcanhar.
        # Não deslize um pé já apoiado para corrigir o outro.
        self.stable = (aligned and abs(self.sole - floor) < _EPS
                       and abs(self.heel - self.ball) < 5.6)
        if self.stable:
            self.delta, self.height = axis, self.sole - a[1]
        else:
            rise, span, self.height = _flat(dist(a, b), size)
            self.delta = v.offset(v.mul(self.forward, span), v.Y, rise)
        self.shift = floor - self.height - a[1]
        self.hinge = rig3d._hinge(p, chain)

    def landing(self, p, retreat):
        hip, _, ankle, toe = self.chain
        root, a = p[hip], p[ankle]
        if self.stable:
            return {ankle: a, toe: p[toe]}
        # Só aproxime do quadril um pé que não alcança o piso na projeção atual.
        x, _, z = v.mix(a, root, retreat)
        at = (x, a[1]+self.shift, z)
        return {ankle: at, toe: v.add(at, self.delta)}

    def turns(self, q):
        """Alternativas de rumo próximas, sem mexer na altura da sola."""
        _, _, ankle, toe = self.chain
        delta = v.sub(q[toe], q[ankle])
        for yaw in sorted(map(radians, range(-15, 55, 3)), key=lambda a: abs(a-self.yaw)):
            angle = (yaw - self.yaw) * self.sign
            dest = v.add(q[ankle], rig3d._spin(delta, v.Y, angle))
            if rig3d._inside(dest):
                yield dict(q, **{toe: dest})

    def bend_forward(self, q):
        hip, knee, ankle, _ = self.chain
        axis = v.unit(v.sub(q[ankle], q[hip]))
        pole = v.unit(rig3d._rejection(self.forward, axis), rig3d._normal(axis))
        q[knee] = rig3d._bend(q[hip], axis, dist(q[hip], q[ankle]), (*self.hinge[:2], axis, pole))


def _candidates(p, feet, both, hands):
    center = p["pelvis"]
    if not both:
        # Pés soltos deslocam a pose inteira até o primeiro apoio. Um pé
        # intencionalmente no ar conserva o seu gesto.
        dy = min(f.shift for f in feet)
        q = rig3d.move(p, "pelvis", *v.offset(center, v.Y, dy), pin_hands=hands)
        for f in feet:
            _, _, ankle, toe = f.chain
            if f.shift - dy < _EPS or f.sole + dy > f.floor + _EPS:
                q[toe] = v.add(q[ankle], f.delta)
        yield q
        return

    hands_fit = rig3d._hand_support(p, hands)
    dy = min(f.shift for f in feet)
    # Um chute alto não deve obrigar o outro joelho a fechar por completo.
    # Primeiro mantenha o passo. Reduza-o só quando faltar alcance.
    for amount in (0., .08, .18, .32, .50, .70, .88, 1.):
        landings = {}
        for f in feet:
            landings.update(f.landing(p, amount))
        change = rig3d._support(p, "pelvis", v.offset(center, v.Y, dy),
                                hands=hands_fit, landings=landings)
        if not change or change["pelvis"][1] - center[1] > max(0., dy) + 30:
            continue
        q = dict(p, **change)
        yield q
        # O antigo plano de dobra de uma perna levantada pode agora apontar
        # para trás. O joelho pode girar sem mover o tornozelo ou a bacia.
        for i in (0, 1, 2):
            adjusted = q.copy()
            for j, foot in enumerate(feet):
                if i == j or i == 2:
                    foot.bend_forward(adjusted)
            yield adjusted


def _orient(q, feet, old, guard, contacts, pins):
    """Tente primeiro um pequeno giro do próprio pé em vez de mover a perna."""
    def blocked(p, ankle, toe):
        if any(k.joint == ankle and d > old.get(k, 0.) + _EPS for k, d in anatomy.excess(p).items()):
            return True
        return any((k[0] == toe or (k[1] is None and k[2] == toe))
                   and d > contacts.get(k, 0.) + _EPS for k, d in guard.contacts(p).items())

    for foot in feet:
        _, _, ankle, toe = foot.chain
        if toe in pins or not blocked(q, ankle, toe):
            continue
        for trial in foot.turns(q):
            if not blocked(trial, ankle, toe):
                q = trial
                break
    return q


def _clear_path(models, index, points, protect):
    if not protect or not models[index]["y"] or len(models) == 1:
        return True
    moving = models[:]
    moving[index] = dict(moving[index], points=points)
    _, hit = collision.Guard(moving, index).place({"y": 0})
    return not hit


def settle(models, index, protect=True):
    """Calcule tudo antes de alterar o editor. Uma tentativa parcial é descartada."""
    model = models[index]
    p = {key: tuple(value) for key, value in model["points"].items()}
    size = model.get("proportions", {}).get("foot", 100) / 100
    floor = model["floor_level"]
    _, _, front = v._across(p, "hip", v.sub(p["pelvis"], p["waist"]))
    front = v.unit((front[0], 0., front[2]), v.Z)
    feet = [_Foot(p, chain, size, floor, front) for chain in rig3d._LEG_CHAINS]
    both = model.get("pin_feet", True)
    pins = model.get("pins", ())
    hands = model.get("pin_hands", ())
    old = anatomy.excess(p)
    if (all(f.stable for f in feet)
            and not any(k.joint in rig3d._LEGS for k in old)):
        if not _clear_path(models, index, p, protect):
            raise ValueError(_OBSTACLE)
        return p
    guard = collision.Guard(models, index, enabled=protect)
    contacts = guard.contacts(p)
    error = _UPRIGHT
    for q in _candidates(p, feet, both, hands):
        if not rig3d.valid(q):
            continue
        conflict = next((k for k in pins if dist(q[k], p[k]) >= _EPS), None)
        if conflict:
            error = _PINNED % rig3d.LABELS[conflict]
            continue
        for k in pins:
            q[k] = p[k]
        issues = anatomy.excess(q)
        if issues or collision._worse(contacts, guard.contacts(q)):
            # Um desenho antigo pode ter sido salvo com a sola no piso e o
            # tornozelo já torcido. Tente corrigir também o excesso anterior.
            q = _orient(q, feet, {} if both else old, guard, contacts, pins)
            issues = anatomy.excess(q)
        if any(amount > old.get(key, 0.) + _EPS or (both and key.joint in rig3d._LEGS)
               for key, amount in issues.items()):
            continue
        heights = [max(_pads(q[ankle], q[toe], size)) for _, _, ankle, toe in rig3d._LEG_CHAINS]
        if abs(max(heights) - floor) > _EPS or (both and abs(min(heights) - floor) > _EPS):
            continue
        if collision._worse(contacts, guard.contacts(q)) or not _clear_path(models, index, q, protect):
            error = _OBSTACLE
            continue
        return q
    raise ValueError(error)
