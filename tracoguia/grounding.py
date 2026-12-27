"""Apoio das mãos, joelhos e pés sobre o piso do editor 3D."""
from functools import partial
from math import acos, atan2, cos, dist, hypot, radians, sin, sqrt

from .i18n import tr
from . import anatomy, body3d as v, collision, rig3d


_EPS = 1.e-6
_UPRIGHT = "Não foi possível apoiar os pés nesta posição. Aproxime os tornozelos do quadril."
_PINNED = "%s é um ponto fixo. Solte a trava em Apoios para tentar novamente."
_OBSTACLE = "O apoio causaria uma colisão. Afaste as figuras ou ajuste as pernas."
_DAMAGED = "O pé não tem comprimento suficiente. Use Reparar pose em Ajustes da pose."


def kneel(standing, shape, measures):
    """Molde em 3D com os dois joelhos apoiados, adaptado ao corpo selecionado."""
    p = standing.copy()
    size = measures.get("foot", 100) / 100
    width = measures.get("leg_width", 100) / 100
    for hip, knee, ankle, toe in rig3d._LEG_CHAINS:
        side = hip[:2]
        sign = -1 if side == "l_" else 1
        thigh, shin = dist(p[hip], p[knee]), dist(p[knee], p[ankle])
        length = dist(p[ankle], p[toe])
        flat, _, heel = v.flat_foot(length, size)
        p[knee] = v.offset(p[hip], v.unit((sign * .24, 1., .16)), thigh)
        # Com quadril estreito e coxas largas, reserve espaço em cada
        # lado do plano central sem alterar as medidas do personagem.
        half = abs(p[hip][0] - p["pelvis"][0])
        for opening in (.34, .46, .60):
            volume = collision._limb(side+"thigh", p[hip], p[knee], shape, width)
            if volume.balls[0][3] > half or all(abs(x-p["pelvis"][0]) >= r for x, _, _, r in volume.balls):
                break
            p[knee] = v.offset(p[hip], v.unit((sign*opening, 1., .16)), thigh)
        # Abra levemente os braços para deixar espaço nas laterais do tronco.
        arm = [side + k for k in ("elbow", "wrist", "hand")]
        p.update(rig3d._turn(p, p[side+"shoulder"], arm, v.Z, -sign * .09, False))
        # Faça o peito do pé e o joelho chegarem à mesma altura. A
        # espessura da canela muda com as medidas e o tipo de corpo.
        dx = -sign * .11 * shin
        lo, hi = 0., min(100., shin)
        for _ in range(28):
            pad = (lo + hi) / 2
            # Com panturrilhas espessas, dê preferência ao apoio do antepé
            # para não alinhar os dedos à canela quase em extensão total.
            rise = flat + min(6., max(0., pad - heel - .10 * shin))
            span = sqrt(length*length - rise*rise)
            depth = max(v.foot_pads((0., 0., 0.), (0., rise, span), size))
            dy = pad - depth
            p[ankle] = v.add(p[knee], (dx, dy, -sqrt(shin*shin - dx*dx - dy*dy)))
            if v.leg_bottom(p, side, shape, width) > p[knee][1] + pad:
                lo = pad
            else:
                hi = pad
        p[toe] = v.add(p[ankle], (sign * .08 * span, rise, -sqrt(1. - .08**2) * span))
    return rig3d._translate(p, p, (0., 85., 45.))


def _lean_for_palms(p, arms, floor, reach):
    """A partir dos joelhos, incline só o necessário para os braços alcançarem."""
    right, _, front = v._across(p, "hip", v.Y)
    angle = 0.
    center = p["pelvis"]
    for (shoulder, _, _, _), (a, b, _, _) in arms:
        ray = v.sub(p[shoulder], center)
        forward = v.dot(ray, front)
        radius = hypot(forward, ray[1])
        # Deixe uma pequena flexão disponível em ambos os cotovelos.
        height = center[1] - (floor - 8. - reach * (a + b))
        if radius < _EPS or height < -radius:
            return None
        angle = max(angle, acos(min(1., height / radius)) - atan2(forward, -ray[1]))
    changes = rig3d._turn(p, center, rig3d._PIVOTS["waist"][1], right, -angle)
    return dict(p, **changes)


def palms(points, floor, sides, shape, measures, *, extension=.95):
    """Apoie as palmas selecionadas sem depender do ângulo da câmera."""
    p = {k: tuple(xyz) for k, xyz in points.items()}
    chains = [rig3d._MEMBERS[s+"wrist"] for s in sides]
    arms = [(chain, rig3d._hinge(p, chain)) for chain in chains]
    if any(floor - 8. - p[c[0]][1] > .99*(h[0] + h[1]) for c, h in arms):
        if not all(anatomy.kneeling(p, s, floor) for s in ("l_", "r_")):
            return None
        p = _lean_for_palms(p, arms, floor, extension)
        if p is None:
            return None
    right, _, front = v._across(p, "shoulder", v.Y)
    sizes = tuple(sorted(dict(measures).items()))
    trunk = collision._trunk(tuple(p[k] for k in collision._CORE), shape, sizes)[0]
    width = dict(sizes).get("arm_width", 100) / 100
    for (shoulder, elbow, wrist, fingers), (a, b, _, _) in arms:
        if all(abs(p[k][1] - floor + 8.) < _EPS for k in (wrist, fingers)):
            continue
        sign = -1. if shoulder.startswith("l_") else 1.
        origin = p[shoulder]
        # Um pouco à frente e para fora do ombro. O braço não deve
        # esticar nem escolher uma dobra para dentro do tronco.
        best = None
        for spread, back in ((12., .85), (24., .5), (40., .3), (58., .25)):
            target = v.offset(v.offset(origin, right, sign * spread), front, 19.)
            dest = anatomy.wrist_target(p, wrist, (target[0], floor, target[2]), floor - 8.)
            chord = v.sub(dest, origin)
            reach, axis = v.length(chord), v.unit(chord)
            if not abs(a-b) + _EPS < reach < a+b - _EPS:
                continue
            out = v.sub(v.mul(right, sign), v.mul(front, back))
            pole = v.unit(rig3d._rejection(out, axis), rig3d._normal(axis))
            bend = rig3d._bend(origin, axis, reach, (a, b, axis, pole))
            arm = collision._limb(shoulder[:2]+"upper_arm", origin, bend, shape, width)
            overlap = collision._depth(trunk, arm, True)
            if best is None or overlap < best[0]:
                best = overlap, dest, bend
            if overlap == 0.:
                break
        if best is None:
            return None
        _, dest, p[elbow] = best
        p[fingers] = v.offset(dest, front, dist(p[wrist], p[fingers]))
        p[wrist] = dest
    if not rig3d.valid(p) or anatomy.upper_floor(p, floor, shape, measures):
        return None
    return p


def on_fours(kneeling, floor, shape, measures):
    """Escolha a menor mudança da bacia que permita os quatro apoios."""
    length = dist(kneeling["l_hip"], kneeling["l_knee"])
    width = measures.get("leg_width", 100) / 100
    size = measures.get("foot", 100) / 100
    sides = ("l_", "r_")
    for amount in (0., .14, .26, .38, .50):
        target = v.offset(kneeling["pelvis"], v.Y, amount * length)
        base = rig3d.sit_back(kneeling, target) if amount else kneeling
        if base is None or anatomy.knee_floor(base, floor, shape, width):
            continue
        best = None
        for extension in (.95, .88, .8):
            pose = palms(base, floor, sides, shape, measures, extension=extension)
            if pose is None or anatomy.excess(pose, floor, size, True):
                continue
            overlap = collision.arm_overlap(pose, shape, measures)
            if best is None or overlap < best[0]:
                best = overlap, pose
            if not overlap:
                break
        if best is not None:
            p = best[1]
            break
    else:
        return None
    # Incline a cabeça em relação ao pescoço de cada personagem. Uma
    # direção absoluta força a cervical de quem tem os braços longos.
    axis = rig3d._across(p, "shoulder")
    neck = v.sub(p["neck"], p["chest"])
    for angle in (36, 24, 12, 0):
        look = rig3d._spin(neck, axis, -radians(angle))
        q = rig3d.move(p, "head", *v.add(p["neck"], look))
        if not anatomy.upper_floor(q, floor, shape, measures):
            return q
    return p


class _Foot:
    def __init__(self, p, chain, size, floor, front, both):
        hip, knee, ankle, toe = chain
        self.chain, self.size = chain, size
        a, b = p[ankle], p[toe]
        self.heel, self.ball = v.foot_pads(a, b, size)
        self.sole = max(self.heel, self.ball)
        self.floor = floor
        self.sign = -1 if hip.startswith("l_") else 1
        # Se a figura inteira estiver no ar, estime a posição do piso no
        # primeiro contato. Um chute isolado não deve recolher os dedos.
        lowest = max(max(v.foot_pads(p[a], p[t], size)) for _, _, a, t in rig3d._LEG_CHAINS)
        self.folded = anatomy.kneeling(p, hip[:2], min(floor, lowest))
        if self.folded:
            front = v.mul(front, -1.)
            self.sign *= -1
        right = (front[2], 0., -front[0])
        axis = v.sub(b, a)
        yaw = self.sign * atan2(v.dot(axis, right), v.dot(axis, front))
        aligned = radians(-15) - _EPS <= yaw <= radians(54) + _EPS
        if not both:
            # Uma passada cruzada pode apontar para dentro. Não force a
            # abertura de uma base dupla quando só uma perna recebe o peso.
            aligned = abs(yaw) <= radians(70)
        # Preserve o rumo escolhido pelo artista. Se os dedos estão virados
        # para trás, recupere a direção pelo joelho no referencial da bacia.
        span = hypot(axis[0], axis[2])
        if self.folded and not aligned:
            yaw = radians(5.)
        elif not aligned or span < .45 * v.length(axis):
            thigh = v.sub(p[knee], p[hip])
            opening = self.sign * atan2(v.dot(thigh, right), v.dot(thigh, front))
            yaw = min(radians(32), max(radians(6), opening))
        self.yaw = yaw
        self.forward = v.add(v.mul(front, cos(yaw)), v.mul(right, self.sign * sin(yaw)))
        # A pose inicial tem os dedos ligeiramente abaixo do calcanhar.
        # Não deslize um pé já apoiado para corrigir o outro.
        self.flat = aligned and abs(self.heel - self.ball) < 5.6
        self.stable = self.flat and abs(self.sole - floor) < _EPS
        if self.stable:
            self.delta, self.height = axis, self.sole - a[1]
        elif self.folded and abs(self.sole - floor) < _EPS and abs(self.heel - self.ball) < 5.6:
            # Recolha só os dedos. Se a sola já toca o chão, mudar a altura
            # do tornozelo afundaria um joelho que também está apoiado.
            self.delta = v.offset(v.mul(self.forward, span), v.Y, axis[1])
            self.height = self.sole - a[1]
        else:
            flat = v.flat_foot(dist(a, b), size)
            if flat is None:
                raise ValueError(tr(_DAMAGED))
            rise, span, self.height = flat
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
        for yaw in sorted(map(radians, range(-69, 70, 3)), key=lambda a: abs(a-self.yaw)):
            angle = (yaw - self.yaw) * self.sign
            dest = v.add(q[ankle], rig3d._spin(delta, v.Y, angle))
            if rig3d._inside(dest):
                yield dict(q, **{toe: dest})

    def bend_forward(self, q):
        hip, knee, ankle, _ = self.chain
        axis = v.unit(v.sub(q[ankle], q[hip]))
        forward = v.mul(self.forward, -1.) if self.folded else self.forward
        pole = v.unit(rig3d._rejection(forward, axis), rig3d._normal(axis))
        q[knee] = rig3d._bend(q[hip], axis, dist(q[hip], q[ankle]), (*self.hinge[:2], axis, pole))

    def single_support(self, q, hands):
        """Destrave a dobra do joelho de apoio sem arrastar o tornozelo."""
        hip, _, ankle, _ = self.chain
        x, gap, z = v.sub(q[ankle], q[hip])
        reach = sum(self.hinge[:2]) * .9995
        room = sqrt(max(0., reach*reach - x*x - z*z)) - gap
        for amount in (0., .18, .4, .65, .85, 1.):
            if amount and room < _EPS:
                break
            trial = q.copy()
            if amount:
                target = v.offset(q["pelvis"], v.Y, -room*amount)
                trial = rig3d.move(q, "pelvis", *target, pin_hands=hands)
                trial = rig3d.move(trial, ankle, *q[ankle])
                if dist(trial[ankle], q[ankle]) > _EPS:
                    continue
                yield trial
                trial = trial.copy()
            self.bend_forward(trial)
            yield trial


def _candidates(p, feet, supports, hands):
    center = p["pelvis"]
    if (len(feet) == 2 and not hands and all(f.flat for f in feet)
            and abs(feet[0].sole - feet[1].sole) < _EPS):
        # Se só a altura mudou, não recalcule o plano de dobra nem o rumo
        # das pontas. Isso também conserva a pose perto do eixo da câmera.
        yield rig3d._translate(p, p, (0., feet[0].floor - feet[0].sole, 0.))
    if len(feet) == 1 and not hands:
        f = feet[0]
        _, _, ankle, toe = f.chain
        if f.shift < -_EPS and all(max(v.foot_pads(p[a], p[t], f.size)) > f.floor
                                   for _, _, a, t in rig3d._LEG_CHAINS):
            # Se a figura toda afundou, tentar erguer só o tornozelo
            # dobraria a perna de apoio sobre ela mesma. Preserve o gesto
            # da perna livre e recupere a figura pelo lado escolhido.
            q = rig3d._translate(p, p, (0., f.shift, 0.))
            q[toe] = v.add(q[ankle], f.delta)
            yield q
    if not supports:
        # Pés soltos deslocam a pose inteira até o primeiro apoio. Um pé
        # intencionalmente no ar conserva o seu gesto.
        dy = min(f.shift for f in feet)
        q = rig3d.move(p, "pelvis", *v.offset(center, v.Y, dy), pin_hands=hands)
        for f in feet:
            _, _, ankle, toe = f.chain
            if f.shift - dy < _EPS or f.sole + dy > f.floor + _EPS:
                q[toe] = v.add(q[ankle], f.delta)
        yield q
        # A perna sem apoio pode estar dobrada demais para assentar a
        # segunda sola. Preserve a direção da ponta e dê só a folga
        # necessária ao tornozelo, resolvendo o joelho pelo mesmo gesto.
        for f in feet:
            gap = f.sole + dy - f.floor
            if f.shift - dy > _EPS and gap > _EPS:
                _, _, ankle, toe = f.chain
                free = dict(q, **{toe: v.add(q[ankle], v.sub(p[toe], p[ankle]))})
                yield rig3d.move(free, ankle, *v.offset(q[ankle], v.Y, -gap - 1.))
        for f in feet:
            if f.shift - dy < _EPS:
                yield from f.single_support(q, hands)
        return

    hands_fit = rig3d._hand_support(p, hands)
    # Em um chute, preserve a altura do tronco e da perna no ar sempre
    # que o joelho de apoio alcançar a grade.
    dy = min(f.shift for f in feet) if len(supports) == 2 else 0.
    # Um chute alto não deve obrigar o outro joelho a fechar por completo.
    # Primeiro mantenha o passo. Reduza-o só quando faltar alcance.
    for amount in (0., .08, .18, .32, .50, .70, .88, 1.):
        landings = {}
        for f in feet:
            landings.update(f.landing(p, amount))
        change = rig3d._support(p, "pelvis", v.offset(center, v.Y, dy),
                                hands=hands_fit, landings=landings, feet=supports)
        if not change or change["pelvis"][1] - center[1] > max(0., dy) + 30:
            continue
        q = dict(p, **change)
        yield q
        # O antigo plano de dobra de uma perna levantada pode agora apontar
        # para trás. O joelho pode girar sem mover o tornozelo ou a bacia.
        for i in ((0, 1, 2) if len(feet) == 2 else (0,)):
            adjusted = q.copy()
            for j, foot in enumerate(feet):
                if i == j or i == 2:
                    foot.bend_forward(adjusted)
            yield adjusted


def _orient(q, feet, old, guard, contacts, pins, limits):
    """Tente primeiro um pequeno giro do próprio pé em vez de mover a perna."""
    def blocked(p, ankle, toe):
        if any(k.joint == ankle and d > old.get(k, 0.) + _EPS for k, d in limits(p).items()):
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
    _, _, front = v._across(p, "hip", v.Y)
    supports = rig3d.read_feet(model)
    feet = [_Foot(p, chain, size, floor, front, len(supports) == 2)
            for chain in rig3d._LEG_CHAINS if not supports or chain[0][:2] in supports]
    required = {k for k in rig3d._LEGS if k[:2] in supports}
    pins = model.get("pins", ())
    hands = model.get("pin_hands", ())
    limits = partial(anatomy.excess, floor=floor, size=size, support=bool(supports))
    old = limits(p)
    if (all(f.stable for f in feet)
            and not any(k.joint in rig3d._LEGS for k in old)):
        if not _clear_path(models, index, p, protect):
            raise ValueError(tr(_OBSTACLE))
        return p
    guard = collision.Guard(models, index, enabled=protect)
    contacts = guard.contacts(p)
    error = tr(_UPRIGHT)
    for q in _candidates(p, feet, supports, hands):
        if not rig3d.valid(q):
            continue
        if len(supports) == 1:
            q = anatomy.slide_free_leg(q, supports[0], floor, size, pins)
        conflict = next((k for k in pins if dist(q[k], p[k]) >= _EPS), None)
        if conflict:
            error = tr(_PINNED) % tr(rig3d.LABELS[conflict])
            continue
        for k in pins:
            q[k] = p[k]
        issues = limits(q)
        if issues or collision._worse(contacts, guard.contacts(q)):
            # Um desenho antigo pode ter sido salvo com a sola no piso e o
            # tornozelo já torcido. Tente corrigir também o excesso anterior.
            q = _orient(q, feet, {} if supports else old, guard, contacts, pins, limits)
            issues = limits(q)
        if any(amount > old.get(key, 0.) + _EPS or key.joint in required
               for key, amount in issues.items()):
            continue
        heights = [max(v.foot_pads(q[ankle], q[toe], size)) for _, _, ankle, toe in rig3d._LEG_CHAINS]
        if abs(max(heights) - floor) > _EPS or any(
                abs(h - floor) > _EPS for h, chain in zip(heights, rig3d._LEG_CHAINS)
                if chain[0][:2] in supports):
            continue
        if collision._worse(contacts, guard.contacts(q)) or not _clear_path(models, index, q, protect):
            error = tr(_OBSTACLE)
            continue
        return q
    raise ValueError(error)
