"""Contato aproximado entre volumes em 3D, antes da projeção da câmera.

A malha de desenho é cara para recalcular a cada amostra da caneta. Usamos
esferas inscritas nas mesmas seções do corpo e caixas para descartar peças
afastadas. O limite atua no alvo da articulação, nunca estica os ossos.
"""
from functools import lru_cache
from itertools import combinations
from math import acos, atan2, ceil, dist, radians, sqrt

from . import anatomy, body3d as v, locks, rig3d
from .space3d import Transform


class _Part:
    __slots__ = ("name", "balls", "bounds", "free")

    def __init__(self, name, balls, free=None):
        self.name, self.balls = name, balls
        self.bounds = tuple(min(b[i] - b[3] for b in balls) for i in range(3)) + tuple(
            max(b[i] + b[3] for b in balls) for i in range(3))
        # Os encaixes de ombros e quadris já nascem dentro do tronco.
        self.free = balls if free is None else free


def _near(a, b):
    return (a[0] < b[3] and a[3] > b[0] and a[1] < b[4] and a[4] > b[1]
            and a[2] < b[5] and a[5] > b[2])


def _depth(a, b, same=False):
    """Maior interpenetração. Uma pose já sobreposta pode se separar."""
    if not _near(a.bounds, b.bounds):
        return 0.
    first = a.balls
    second = b.free if same and a.name == "torso" else b.balls
    if len(first) > len(second):
        first, second = second, first
    depth = 0.
    for x, y, z, r in first:
        for u, w, t, s in second:
            limit = r + s - depth
            dx = x-u
            if abs(dx) >= limit:
                continue
            dy = y-w
            if abs(dy) >= limit:
                continue
            dz = z-t
            square = dx*dx + dy*dy + dz*dz
            if square < limit*limit:
                depth = r + s - sqrt(square)
    return depth


def _ellipse(center, right, front, rx, rz):
    # O eixo medial de uma elipse é um segmento. A união desses círculos
    # aproxima a seção sem inflar a barriga de um tronco largo e fino.
    if rx < rz:
        right, rx, rz = front, rz, rx
    eccentricity = 1 - (rz / rx)**2
    n = max(1, ceil((rx - rz) / 16))
    for i in range(-n, n + 1):
        t = i / n
        r = rz * sqrt(1 - eccentricity * t*t)
        yield (*v.offset(center, right, rx * eccentricity * t), .96 * r)


_CORE = ("head", "neck", "chest", "waist", "pelvis", "l_hip", "r_hip", "l_shoulder", "r_shoulder")


@lru_cache(maxsize=96)
def _trunk(coords, shape, measures):
    p = dict(zip(_CORE, coords))
    sections = v.torso_sections(p, shape, measures)
    trunk = []
    for i in range(2, 8):
        current = sections[i]
        trunk.extend(_ellipse(*current))
        if i < 7:
            nxt = sections[i+1]
            n = ceil(dist(current[0], nxt[0]) / 28)
            for j in range(1, n):
                t = j/n
                trunk.extend(_ellipse(v.mix(current[0], nxt[0], t),
                                      v.unit(v.mix(current[1], nxt[1], t)),
                                      v.unit(v.mix(current[2], nxt[2], t)),
                                      current[3]*(1-t) + nxt[3]*t, current[4]*(1-t) + nxt[4]*t))
    size = dict(measures).get("head", 100) / 100
    _, across, forward, _, _ = sections[0]
    _, down, front = v.frame(v.offset(v.sub(p["neck"], p["head"]), forward, 14), across)
    head = [(*v.offset(v.offset(p["head"], down, y * size), front, z * size), r * size)
            for y, z, r in ((-13, -2, 41), (12, 2, 38), (31, 11, 25))]
    neck = v.mix(p["head"], p["neck"], .55)
    n = max(1, ceil(dist(neck, sections[0][0]) / 18))
    trunk.extend((*v.mix(neck, sections[0][0], i/n), 16 * min(size, 1.)) for i in range(n+1))
    return _Part("torso", trunk), _Part("head", head)


_PROFILE = {"upper_arm": v._UPPER, "forearm": v._FORE, "thigh": v._THIGH, "shin": v._SHIN}
_WIDTH = {"upper_arm": "arm_width", "forearm": "arm_width", "thigh": "leg_width",
          "shin": "leg_width", "hand": "hand", "foot": "foot"}


@lru_cache(maxsize=256)
def _radii(part, n, shape, size):
    if part == "hand":
        curve = ((0, 8), (.4, 11), (.7, 9), (1, 4))
    elif part == "foot":
        curve = ((0, 15), (.65, 14), (1, 8))
    else:
        curve = tuple((t, (min(rx, rz) + v.girth(shape, part, t)) * .96)
                      for t, rx, rz in _PROFILE[part])
    radii = []
    for i in range(n+1):
        t = i/n
        for (a, ra), (b, rb) in zip(curve, curve[1:]):
            if t <= b:
                radii.append(size * ((b-t)*ra + (t-a)*rb)/(b-a))
                break
    return radii


@lru_cache(maxsize=1024)
def _limb(name, a, b, shape, size):
    part = name[2:]
    if part == "foot":
        a = v.offset(a, v.Y, 19)
    n = max(4, ceil(dist(a, b) / (size * (8 if part == "hand" else 12))))
    balls = [(*v.mix(a, b, i/n), r) for i, r in enumerate(_radii(part, n, shape, size))]
    free = None
    if part in ("upper_arm", "thigh"):
        # Na axila e na virilha, a junção é flexível. Aumente o raio de
        # contato gradualmente até ele cobrir o osso inteiro, antes do fim.
        start = .30 if part == "upper_arm" else .38
        free = [(*ball[:3], ball[3] * min(1., (i/n - start) / .53))
                for i, ball in enumerate(balls) if i/n > start]
    return _Part(name, balls, free)


def _parts(p, transform):
    return _volumes(p, transform.shape, transform.proportions)


def _volumes(p, shape, measures):
    out = list(_trunk(tuple(tuple(p[k]) for k in _CORE), shape, measures))
    sizes = dict(measures)
    for chain in rig3d._CHAINS:
        names = (("upper_arm", "forearm", "hand") if chain[0].endswith("shoulder") else
                 ("thigh", "shin", "foot"))
        for a, b, part in zip(chain, chain[1:], names):
            size = sizes.get(_WIDTH[part], 100) / 100
            out.append(_limb(a[:2] + part, tuple(p[a]), tuple(p[b]), shape, size))
    return tuple(out)


# Peças vizinhas compartilham o encaixe da articulação.
_NEIGHBORS = {(0, 1)} | {(i, i+1) for base in (2, 5, 8, 11) for i in (base, base+1)}
_PAIRS = tuple(pair for pair in combinations(range(14), 2) if pair not in _NEIGHBORS)


def _self_contacts(parts):
    result = {}
    for a, b in _PAIRS:
        d = _depth(parts[a], parts[b], True)
        if d:
            result[parts[a].name, None, parts[b].name] = d
    return result


def arm_overlap(p, shape, measures):
    """Compare alternativas de apoio sem penalizar uma sobreposição entre as pernas."""
    parts = _volumes(p, shape, tuple(sorted(dict(measures).items())))
    arms = ("upper_arm", "forearm", "hand")
    return sum(d for (a, _, b), d in _self_contacts(parts).items()
               if a.endswith(arms) or b.endswith(arms))


def _space(model):
    return (model["x"], model["y"], model["z"], model["turn"],
            model.get("scale", 100), model["floor_level"])


def _transform(params):
    x, y, z, turn, scale, floor = params
    return Transform(dict(x=x, y=y, z=z, turn=turn, scale=scale, floor_level=floor))


@lru_cache(maxsize=96)
def _map(parts, source, dest=None):
    """Volumes de outra figura no espaço local do ativo, ou no espaço da cena."""
    src = _transform(source)
    if dest is None:
        move, factor = src.world, src.scale
    else:
        dst = _transform(dest)
        factor = src.scale / dst.scale

        def move(point):
            return dst.local(src.world(point))
    return tuple(_Part(piece.name, [(*move(ball[:3]), ball[3]*factor) for ball in piece.balls])
                 for piece in parts)


def _between(parts, neighbors):
    for i, other in neighbors:
        for a in parts:
            for b in other:
                depth = _depth(a, b)
                if depth:
                    yield (a.name, i, b.name), depth


def _worse(previous, now):
    return next((k for k, d in now.items() if d > previous.get(k, 0.) + 1e-7), None)


class Guard:
    def __init__(self, models, index, *, enabled=True, realistic=False, limit_ankles=True):
        self.enabled, self.realistic = enabled, realistic
        self.limit_ankles = limit_ankles
        self.model = models[index]
        self.transform = Transform(self.model)
        self.foot_size = self.model.get("proportions", {}).get("foot", 100) / 100
        self.others = [(i, _parts(m["points"], Transform(m)), _space(m))
                       for i, m in enumerate(models) if enabled and i != index]
        self.local = [(i, _map(parts, space, _space(self.model))) for i, parts, space in self.others]

    def contacts(self, points):
        if not self.enabled:
            return {}
        parts = _parts(points, self.transform)
        result = _self_contacts(parts)
        result.update(_between(parts, self.local))
        return result

    def _closest(self, points, hit):
        local = {part.name: part for part in _parts(points, self.transform)}
        key, peer, other = hit
        a = local[key]
        b = (local[other] if peer is None else
             next(part for part in dict(self.local)[peer] if part.name == other))
        balls = b.free if peer is None and key == "torso" else b.balls
        _, x, y = min((dist(x[:3], y[:3])-x[3]-y[3], x, y) for x in a.balls for y in balls)
        return x, y

    def touch(self, points, hit):
        """Ponto da superfície próximo do obstáculo, para o sinal no editor."""
        if isinstance(hit, anatomy.Limit):
            return points[hit.joint]
        x, y = self._closest(points, hit)
        return v.mix(x[:3], y[:3], x[3]/(x[3]+y[3]))

    def _guide_elbow(self, q, wrist, before, hit):
        """Gira só o cotovelo em torno da reta ombro-pulso, pelo menor arco.

        Cada esfera do braço percorre um círculo. Pela lei dos cossenos
        obtemos o giro até a tangência com o obstáculo, sem mudar o pulso.
        """
        side = wrist[:2]
        origin, elbow = q[side+"shoulder"], side+"elbow"
        axis = v.unit(v.sub(q[wrist], origin))
        radius = v.sub(q[elbow], origin)
        allowed = (side+"upper_arm", side+"forearm")
        turn = 0.
        for _ in range(7):
            if hit[1] is not None or (hit[0] not in allowed and hit[2] not in allowed):
                return None
            obstacle, arm = self._closest(q, hit)
            if hit[0] in allowed:
                obstacle, arm = arm, obstacle
            a, b = v.sub(arm, origin), v.sub(obstacle, origin)
            height = v.dot(v.sub(a, b), axis)
            u = rig3d._rejection(a, axis)
            w = rig3d._rejection(b, axis)
            denom = 2 * v.length(u) * v.length(w)
            if denom < 1.e-7:
                return None
            gap = arm[3] + obstacle[3] - before.get(hit, 0.)
            cosine = (v.dot(u,u) + v.dot(w,w) + height*height - gap*gap) / denom
            if cosine <= -1:
                return None
            angle = atan2(v.dot(axis, v.cross(w, u)), v.dot(u, w))
            extra = acos(min(1., cosine)) - abs(angle) + .0001
            turn += extra if angle >= 0 else -extra
            if abs(turn) > radians(65):
                return None
            pos = v.add(origin, rig3d._spin(radius, axis, turn))
            if not rig3d._inside(pos):
                return None
            q = dict(q, **{elbow: pos})
            now = self.contacts(q)
            hit = _worse(before, now)
            if hit is None:
                return q, now
        return None

    @staticmethod
    def _open(q, pivot, moving, obstacle, arm, budget):
        """Afasta uma cadeia rígida pela menor rotação até a superfície."""
        a, b = v.sub(arm, pivot), v.sub(obstacle, pivot)
        axis = v.cross(b, a)
        product = v.length(a) * v.length(b)
        if product < 1.e-7 or v.length(axis) < 1.e-7:
            return None
        gap = obstacle[3] + arm[3]
        cosine = (v.dot(a, a) + v.dot(b, b) - gap*gap)/(2*product)
        if cosine <= -1:
            return None
        delta = acos(min(1., cosine)) - atan2(v.length(axis), v.dot(a, b)) + .0001
        if delta > budget:
            return None
        axis = v.unit(axis)
        for key in moving:
            q[key] = v.add(pivot, rig3d._spin(v.sub(q[key], pivot), axis, delta))
        if not rig3d.valid(q):
            return None
        return budget - delta

    def fit_arms(self, points):
        """Sugere um encaixe para uma pose transferida para um corpo mais largo.

        Primeiro tente manter pulso e mão no lugar. Se a própria mão ficar
        dentro do tronco, abra o braço em torno do ombro até a tangência.
        Limite a sugestão a mudanças pequenas, sem deslocar o resto da pose.
        """
        initial = self.contacts(points)
        q = points.copy()
        for side in ("l_", "r_"):
            names = (side+"upper_arm", side+"forearm", side+"hand")

            def affected(pair):
                return pair[1] is None and pair[0] in ("torso", "head") and pair[2] in names

            before = {k: d for k, d in initial.items() if not affected(k)}
            shoulder = points[side+"shoulder"]
            moving = (side+"elbow", side+"wrist", side+"hand")
            budget = radians(25)
            for _ in range(10):
                now = self.contacts(q)
                hits = [k for k in now if affected(k)]
                if not hits:
                    break
                hit = max(hits, key=now.get)
                if self.model.get("pins") and any(k in self.model["pins"] for k in moving):
                    return None
                guided = self._guide_elbow(q, side+"wrist", before, hit)
                if guided:
                    q = guided[0]
                    break
                obstacle, arm = self._closest(q, hit)
                budget = self._open(q, shoulder, moving, obstacle, arm, budget)
                if budget is None:
                    return None
            else:
                return None
        # Ao cruzar os braços, abrir o ombro pode levar o antebraço até a
        # palma oposta. Tente compensar só com uma pequena rotação da mão.
        budget = radians(18)
        for _ in range(5):
            hit = _worse(initial, self.contacts(q))
            if not hit:
                return q if q != points else None
            if hit[1] is not None or not (hit[0].endswith("hand") or hit[2].endswith("hand")):
                break
            hand, obstacle = self._closest(q, hit)
            key = hit[0]
            if not key.endswith("hand"):
                key = hit[2]
                hand, obstacle = obstacle, hand
            if key in self.model.get("pins", ()):
                break
            budget = self._open(q, q[key[:2]+"wrist"], [key], obstacle, hand, budget)
            if budget is None:
                break
        return None

    def move(self, original, key, start, target, *, pins=(), pin_feet=False, pin_hands=(),
             toe_limit=None):
        floor = self.transform.local_floor
        supports = rig3d.foot_sides(pin_feet)
        if self.realistic and key.endswith("_foot") and key not in pins:
            ankle = key[:2]+"ankle"
            # Nenhuma inclinação da ponta corrige um tornozelo enterrado.
            # Preserve o rumo até o artista levantar a perna ou usar o botão.
            if original[ankle][1] >= floor:
                return self.model["points"], start, anatomy.Limit(ankle, "submerso")
        width = self.model.get("proportions", {}).get("leg_width", 100) / 100
        if (self.realistic and key.endswith("_knee") and key[:2] in supports
                and anatomy.kneeling(original, key[:2], floor)):
            # Com o joelho e o pé apoiados, gire a dobra no eixo da perna.
            pins = (*pins, *rig3d._MEMBERS[key][2:])
        tilt = self.realistic and key in rig3d._HIPS and any(
            anatomy.kneeling(original, side, floor) for side in supports)
        rocking = (self.realistic and key == "pelvis" and len(supports) == 2
                   and all(k.endswith(("_knee", "_ankle", "_foot")) for k in pins)
                   and all(anatomy.kneeling(original, s, floor) and
                           abs(floor - v.leg_bottom(original, s, self.transform.shape, width)) < 1.
                           for s in supports))
        lower = (len(supports) == 1
                 and (key in ("pelvis", "l_hip", "r_hip") or (key == "chest" and pin_hands)))
        slide = self.realistic and key not in pins and key.endswith(("_ankle", "_foot"))
        if slide and key.endswith("_ankle"):
            slide = not any(k in pins for k in rig3d._MEMBERS[key][1:])
        goal = anatomy.floor_target(original, key, target, floor, self.foot_size) if slide else target
        palm = (self.realistic and key.endswith("_wrist") and key not in pins
                and key[:2]+"hand" not in pins)
        if palm:
            level = max(original[key][1], floor - 8.)
            goal = anatomy.wrist_target(original, key, target, level)

        def solve(pos):
            if rocking:
                seated = rig3d.sit_back(original, pos, pin_hands)
                if seated is not None:
                    return seated
            if slide:
                pos = goal if pos == target else anatomy.floor_target(original, key, pos, floor, self.foot_size)
            if palm:
                pos = goal if pos == target else anatomy.wrist_target(original, key, pos, level)
            q = locks.move(original, key, *pos, pins=pins, pin_feet=pin_feet, pin_hands=pin_hands)
            if tilt:
                # Inclinar a bacia com os dois joelhos no piso afundaria um
                # deles. Eleve o tronco só até caber, respeitando as travas.
                for _ in range(4):
                    depth = max(anatomy.knee_floor(q, floor, self.transform.shape, width).values(), default=0.)
                    if not depth:
                        break
                    lifted = v.offset(q["pelvis"], v.Y, -1.05 * depth - .01)
                    q = locks.move(q, "pelvis", *lifted, pins=pins, pin_feet=pin_feet, pin_hands=pin_hands)
            if lower:
                q = anatomy.slide_free_leg(q, supports[0], floor, self.foot_size, pins, original)
            return q

        if not self.realistic and not self.enabled:
            return solve(target), target, None
        wrist = key if key.endswith("_wrist") and key[:2]+"elbow" not in pins else None
        follow = None
        if (self.realistic and key.endswith(("_wrist", "_ankle"))
                and rig3d._MEMBERS[key][-1] not in pins):
            def follow(q):
                return anatomy.follow_tip(original, q, key, floor, self.foot_size, pin_feet or slide)
        # A ponta tem seu próprio limite. Soltar o tornozelo só evita que
        # seu ângulo trave os movimentos da perna e da bacia.
        ankles = self.limit_ankles or key.endswith("_foot")

        def limits(q):
            issues = anatomy.excess(q, floor, self.foot_size, pin_feet or slide, limit_ankles=ankles)
            if key.endswith("_foot"):
                over = anatomy.toe_direction(q, key, floor)
                if over > 1.e-6:
                    issues[anatomy.Limit(key[:2]+"ankle", "giro da ponta")] = over
            if toe_limit:
                over = toe_limit(q)
                if over > 1.e-6:
                    issues[anatomy.Limit(key[:2]+"ankle", "projeção")] = over
            if pin_feet:
                issues.update(anatomy.knee_floor(q, floor, self.transform.shape, width))
            if pin_feet or pin_hands or key != "pelvis":
                issues.update(anatomy.upper_floor(q, floor, self.transform.shape, self.transform.proportions))
            return issues

        q, reached, hit = self._limit(self.model["points"], start, target, solve, limits, wrist, follow)
        if not hit and goal != target and (not palm or q[key][1] >= level - 1.e-5):
            hit = anatomy.Limit(key if palm else key[:2] + "ankle", "piso")
        return q, reached, hit

    def _limit(self, points, start, target, solve, limits, wrist, follow):
        """Segue a trajetória da caneta e refina o primeiro contato.

        A distância entre as articulações é verificada depois da cinemática
        inversa. Um pequeno movimento do pulso pode mover muito o cotovelo.
        """
        def evaluate(q):
            if follow:
                q = follow(q)
            now = self.contacts(q)
            hit = _worse(depths, now)
            if hit and wrist:
                guided = self._guide_elbow(q, wrist, depths, hit)
                if guided:
                    q, now = guided
                    if follow:
                        q = follow(q)
                        now = self.contacts(q)
                    hit = _worse(depths, now)
            if self.realistic and not hit:
                now.update(limits(q))
                hit = _worse(depths, now)
            return q, now, hit

        end = solve(target)
        if end == points:
            return points, target, None
        lo, last, depths = start, points, self.contacts(points)
        if self.realistic:
            depths.update(limits(points))
        # Separe o caminho do alvo original da correção de contato. Um
        # cotovelo já desviado não deve subdividir o gesto indefinidamente.
        previous = solve(start) if wrist or follow else points
        pending = [(target, end, 0)]
        while pending:
            hi, q, level = pending.pop()
            large = any(dist(q[k], previous[k]) > 10. for k in q)
            if not large or level >= 12:
                candidate, next_depths, hit = evaluate(q)
                large = not hit and any(dist(candidate[k], last[k]) > 12. for k in q)
            if large and level < 12:
                mid = v.mix(lo, hi, .5)
                pending.append((hi, q, level+1))
                pending.append((mid, solve(mid), level+1))
                continue
            if hit is not None:
                for _ in range(9):
                    mid = v.mix(lo, hi, .5)
                    probe, _, blocked = evaluate(solve(mid))
                    if blocked is None:
                        last, lo = probe, mid
                    else:
                        hi = mid
                return last, lo, hit
            lo, last, depths, previous = hi, candidate, next_depths, q
        return last, target, None

    def place(self, fields):
        """Deslocamento do corpo inteiro no palco, com rotação em graus inteiros."""
        if not self.others:
            return fields, None
        m = self.model
        world = [(i, _map(parts, space)) for i, parts, space in self.others]
        local = _parts(m["points"], self.transform)
        body = _map(local, _space(m))
        if "turn" in fields:
            angle = round(m["turn"])
            stop = fields["turn"]
            step = 1 if stop > angle else -1
            prior = dict(_between(body, world))
            for turn in range(angle + step, stop + step, step):
                sample = _map(local, _space(dict(m, turn=turn)))
                now = dict(_between(sample, world))
                hit = _worse(prior, now)
                if hit is not None:
                    return {"turn": turn - step}, hit
                prior = now
            return fields, None
        dx, dy, dz = (fields.get(key, m[key]) - m[key] for key in "xyz")
        delta = dx, -dy, dz
        speed2 = v.dot(delta, delta)
        if not speed2:
            return fields, None
        # Primeiro instante em que duas esferas se tocam. A varredura é
        # contínua mesmo num salto de vários corpos em um só evento.
        t, hit = 1., None
        for a in body:
            box = tuple(a.bounds[i] + min(0, delta[i]) for i in range(3)) + tuple(
                a.bounds[i+3] + max(0, delta[i]) for i in range(3))
            for i, other in world:
                for b in other:
                    if not _near(box, b.bounds):
                        continue
                    for x, y, z, r in a.balls:
                        for u, w, h, s in b.balls:
                            rx, ry, rz = x-u, y-w, z-h
                            approach = -rx*dx + ry*dy - rz*dz
                            if approach <= 0:
                                continue
                            gap = rx*rx + ry*ry + rz*rz - (r+s)**2
                            discriminant = approach*approach - speed2*gap
                            if discriminant <= 0:
                                continue
                            first = max(0., (approach-sqrt(discriminant))/speed2)
                            if first < t:
                                t, hit = first, (a.name, i, b.name)
        if hit is None:
            return fields, None
        return {k: m[k] + t * (dest - m[k]) for k, dest in fields.items()}, hit
