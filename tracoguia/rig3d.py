"""Articulação em espaço de modelo. X à direita, Y para baixo e Z para a frente."""

from math import atan2, cos, hypot, isfinite, radians, sin, sqrt

from . import rig


LABELS, PRESETS = rig.LABELS, rig.PRESETS
_LIMITS = ((-200, 800), (-200, 1040), (-500, 500))
_EPS = 1e-8
_CHAINS = tuple(tuple(side + name for name in limb)
                for side in rig._SIDES for limb in (rig._ARM, rig._LEG))
_MEMBERS = {key: chain for chain in _CHAINS for key in chain}
_ARMS = tuple(side + k for side in rig._SIDES for k in rig._ARM)
_LEGS = tuple(side + k for side in rig._SIDES for k in rig._LEG)
_CHEST = ("neck", "head") + _ARMS
_HIPS = ("l_hip", "r_hip")
_LEG_CHAINS = tuple(_MEMBERS[hip] for hip in _HIPS)
# Cada controle movimenta um conjunto rígido em torno de um pivô.
_PIVOTS = {
    "head": ("neck", ("head",)),
    "neck": ("chest", _CHEST),
    "chest": ("waist", ("chest",) + _CHEST),
    "waist": ("pelvis", ("waist", "chest") + _CHEST),
    "l_shoulder": ("chest", _CHEST), "r_shoulder": ("chest", _CHEST),
    "l_hip": ("pelvis", _LEGS), "r_hip": ("pelvis", _LEGS),
}
_UP, _RIGHT = (0, -1, 0), (1, 0, 0)
# Flexões da pélvis à cabeça, giro e inclinação da bacia, torção dos ombros.
_COSINES = tuple(cos(radians(a)) for a in (55, 32, 28, 55, 55, 39, 61))

# Profundidades na ordem da coluna, braço E, perna E, braço D, perna D.
# X e Y permanecem idênticos aos dos moldes planos, inclusive na pose sentada.
_DEPTHS = (
    ((18, 4, 10, -3, 0), (0, -15, 12, 25), (0, 19, 0, 62),
     (0, -15, 12, 25), (0, 19, 0, 62)),
    ((28, 12, 10, 0, 0), (21, 1, -48, -69), (-16, -12, -71, -9),
     (-20, -32, 24, 45), (15, 70, 54, 116)),
    ((46, 24, 15, 5, 0), (24, -11, 18, 37), (-21, -40, -75, -13),
     (-25, -46, -8, 20), (21, 70, 36, 98)),
    ((35, 14, 8, 1, 0), (33, 17, 55, 94), (25, 137, 125, 183),
     (-33, -28, 48, 72), (-25, 70, 82, 140)),
    ((20, 6, 7, 0, 0), (5, -15, 44, 72), (0, 19, 0, 62),
     (-5, 17, 48, 60), (0, 19, 0, 62)),
)


def preset(index=0):
    """Devolve os 21 pontos do molde com profundidade, sem projetá-los."""
    xy = rig.preset(index)
    return {key: (*xy[key], z)
            for group, depths in zip((rig._SPINE,) + _CHAINS, _DEPTHS[index])
            for key, z in zip(group, depths)}


def _inside(point):
    return (isinstance(point, (list, tuple)) and len(point) == 3
            and all(type(v) in (float, int) and low <= v <= high and isfinite(v)
                    for v, (low, high) in zip(point, _LIMITS)))


def valid(points):
    return (isinstance(points, dict) and points.keys() == LABELS.keys()
            and all(_inside(p) for p in points.values()))


def _add(a, b):
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def _sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _mul(v, s):
    return v[0] * s, v[1] * s, v[2] * s


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(v, fallback=(0, 1, 0)):
    length = hypot(*v)
    return _mul(v, 1 / length) if length > _EPS else fallback


def _rejection(v, axis):
    """Componente de v perpendicular ao vetor unitário axis."""
    return _sub(v, _mul(axis, _dot(v, axis)))


def _normal(axis):
    basis = (1, 0, 0) if abs(axis[0]) < .8 else (0, 1, 0)
    return _unit(_cross(axis, basis))


def _rotation(start, end):
    """Rotação mais curta entre vetores unitários, inclusive no caso antiparalelo."""
    axis = _cross(start, end)
    return _unit(axis, _normal(start)), atan2(hypot(*axis), _dot(start, end))


def _spin(v, axis, angle):
    c, s = cos(angle), sin(angle)
    return _add(_add(_mul(v, c), _mul(_cross(axis, v), s)),
                _mul(axis, _dot(axis, v) * (1 - c)))


def _spine(p):
    keys = rig._SPINE[::-1]
    return tuple(_unit(_sub(p[b], p[a]), _UP) for a, b in zip(keys, keys[1:]))


def _across(p, name):
    return _unit(_sub(p["r_" + name], p["l_" + name]), _RIGHT)


def _lift(right, spine):
    """Transporta a lateral da bacia pela coluna para medir só a torção."""
    axis = _unit(_rejection(right, spine[0]), _normal(spine[0]))
    for start, end in zip(spine, spine[1:3]):
        axis = _spin(axis, *_rotation(start, end))
    return axis


def _hip_forward(p):
    return _unit(_cross(_UP, _across(p, "hip")), (0., 0., 1.))


def _posture(p):
    spine = _spine(p)
    hip = _across(p, "hip")
    shoulder = _across(p, "shoulder")
    # A bacia inclina o tronco à frente sem pedir toda a flexão à coluna.
    # Meça a distância ao arco desse movimento. Inclinações laterais e
    # para trás mantêm o limite original.
    forward = _hip_forward(p)
    front, up = _dot(forward, spine[0]), _dot(_UP, spine[0])
    tilt = min(radians(58), max(0., atan2(front, up)))
    lean = up*cos(tilt) + front*sin(tilt)
    return ((lean,) + tuple(_dot(a, b) for a, b in zip(spine, spine[1:]))
            + (_dot(_RIGHT, hip), hypot(*_cross(hip, spine[0])),
               _dot(_lift(hip, spine), shoulder)))


def _bounded(solve, allowed=None, hands=None):
    """Se uma ponta sair da área, limita o gesto em conjunto, sem cortar ossos."""
    def ok(changes):
        return (changes is not None and (hands is None or hands(changes))
                and all(map(_inside, changes.values()))
                and (allowed is None or allowed(changes)))

    end = solve(1.0)
    if ok(end):
        return end
    low, high, best = 0.0, 1.0, {}
    for _ in range(20):
        mid = (low + high) / 2
        candidate = solve(mid)
        if ok(candidate):
            low, best = mid, candidate
        else:
            high = mid
    return best


def _translate(p, keys, delta):
    d = list(delta)
    for key in keys:
        for i, (low, high) in enumerate(_LIMITS):
            d[i] = max(low - p[key][i], min(high - p[key][i], d[i]))
    # A soma na borda pode exceder o limite em uma unidade de arredondamento.
    return {k: tuple(max(lo, min(hi, v)) for v, (lo, hi) in zip(_add(p[k], d), _LIMITS))
            for k in keys}


def _rotate(p, pivot, keys, target, handle=None, hands=None):
    origin = p[pivot]
    start, end = _sub(p[handle or keys[0]], origin), _sub(target, origin)
    if min(hypot(*start), hypot(*end)) < _EPS:
        return {}
    axis, angle = _rotation(_unit(start), _unit(end))
    return _turn(p, origin, keys, axis, angle, handle is not None, hands)


def _turn(p, origin, keys, axis, angle, torso=True, hands=None):
    def solve(t):
        return {k: _add(origin, _spin(_sub(p[k], origin), axis, angle * t)) for k in keys}

    if not torso:
        return _bounded(solve)
    # Uma pose antiga fora dos limites ainda pode voltar para dentro deles.
    bounds = tuple(min(a, b) - 1e-9 for a, b in zip(_COSINES, _posture(p)))

    def allowed(changes):
        return all(v >= limit for v, limit in zip(_posture({**p, **changes}), bounds))

    return _bounded(solve, allowed, hands)


def _lean_target(p, key, target):
    """Traduzir uma puxada para baixo em arco, mesmo vista de frente."""
    center = p["pelvis"]
    front = _hip_forward(p)
    start, delta = _sub(p[key], center), _sub(target, p[key])
    down, advance = delta[1], _dot(delta, front)
    if down <= 0. or advance <= -.65 * down:
        return target
    # Puxar na direção do pivô deixa o ângulo indefinido. Complete a
    # profundidade com o arco da coluna, sem perder o ajuste de lado.
    ray = _sub(target, center)
    span = hypot(start[1], _dot(start, front))
    if span < _EPS:
        return target
    angle = atan2(_dot(start, front), -start[1])
    goal = atan2(_dot(ray, front), -ray[1])
    if angle < radians(-12) or angle > radians(90):
        return target
    # Perto de uma vertical, não use o azimute do cursor que acabou
    # de cruzar o pivô. Ali até um pixel pode significar meia-volta.
    straight = min(1., max(0., (.65 - abs(advance / down)) / .45))
    arc = min(radians(110), angle + radians(90) * down / span)
    goal = (1. - straight) * goal + straight * arc
    side = _cross(front, _UP)
    direction = _add(_mul(front, sin(goal)), _mul(_UP, cos(goal)))
    return _add(center, _add(_mul(side, _dot(ray, side)), _mul(direction, span)))


def _bow(p, target, hands):
    """Ao puxar o tórax para a frente, continue o arco pela cintura."""
    center = p["pelvis"]
    front = _hip_forward(p)

    def tilt(point):
        vec = _sub(point, center)
        return atan2(_dot(vec, front), _dot(vec, _UP))

    waist, chest, goal = tilt(p["waist"]), tilt(p["chest"]), tilt(target)
    # Preserve o ajuste fino do tórax e deixe o quadril absorver o resto.
    if goal > max(chest, waist + radians(12)):
        swing = min(goal, radians(118)) - max(chest, waist + radians(12))
    elif waist > 0. and goal < min(chest, waist - radians(12)):
        swing = max(-waist, goal - min(chest, waist - radians(12)))
    else:
        return {}
    # Divida também o deslocamento lateral entre cintura e tórax, em
    # especial ao arrastar em vista de três quartos.
    axis, angle = _rotation(_unit(_sub(p["chest"], center)), _unit(_sub(target, center)))
    fraction = swing / (goal - chest)
    return _turn(p, center, _PIVOTS["waist"][1], axis, angle * fraction, hands=hands)


def _hinge(p, chain):
    """Medidas e plano de dobra que devem sobreviver à troca de apoio."""
    root, joint, end, _ = chain
    arm = _sub(p[joint], p[root])
    chord = _sub(p[end], p[root])
    a, b = hypot(*arm), hypot(*_sub(p[end], p[joint]))
    direction = _unit(chord)
    bias = (0, 0, -1 if joint.endswith("elbow") else 1)
    fallback = _unit(_rejection(bias, direction), _normal(direction))
    # Na extensão completa, subtrair duas projeções quase iguais deixa
    # um resíduo axial. O duplo produto mantém a dobra perpendicular ao
    # eixo ao normalizar esse vetor, mesmo com segmentos assimétricos.
    hint = _unit(_cross(direction, _cross(arm, direction)), fallback)
    return a, b, direction, hint


def _bend(origin, axis, reach, hinge):
    """Interseção das esferas centradas nas duas pontas de um membro."""
    a, b, direction, hint = hinge
    if reach <= _EPS:
        return _add(origin, _mul(hint, a))
    along = (a * a - b * b + reach * reach) / (2 * reach)
    height = sqrt(max(0.0, a * a - along * along))
    # Transportar o plano da dobra evita inverter o cotovelo ou o joelho.
    normal = _spin(hint, *_rotation(direction, axis))
    return _add(origin, _add(_mul(axis, along), _mul(normal, height)))


def _ik(p, chain, target):
    """A mão e o pé conservam a orientação inicial ao mover o pulso ou tornozelo."""
    root, joint, end, tip = chain
    origin = p[root]
    chord = _sub(p[end], origin)
    hinge = _hinge(p, chain)
    a, b, direction, _ = hinge
    if a + b < _EPS:
        return {}
    delta = _sub(target, p[end])

    def solve(t):
        v = _add(chord, _mul(delta, t))
        axis = _unit(v, direction)
        reach = max(abs(a - b), min(a + b, hypot(*v)))
        dest = _add(origin, _mul(axis, reach))
        changes = {end: dest, tip: _add(p[tip], _sub(dest, p[end]))}
        if reach > _EPS:
            changes[joint] = _bend(origin, axis, reach, hinge)
        return changes

    return _bounded(solve)


def _hand_support(p, sides):
    """Corrige os dois braços antes de aceitar cada candidato de tronco e pernas."""
    if not sides:
        return None
    arms = []
    for side in rig._SIDES:
        if side not in sides:
            continue
        chain = _MEMBERS[side + "shoulder"]
        hinge = _hinge(p, chain)
        a, b = hinge[:2]
        span = hypot(*_sub(p[chain[2]], p[chain[0]]))
        # Evita tanto a inversão na extensão total quanto fechar completamente
        # o cotovelo. Permite sair de poses anteriores que excedam esses limites.
        low = min(span, max(abs(a - b), .25 * (a + b)))
        high = max(span, .9995 * (a + b))
        arms.append((chain, hinge, low, high))

    def fit(changes):
        for (shoulder, elbow, wrist, fingers), hinge, low, high in arms:
            if shoulder not in changes:
                continue
            origin = changes[shoulder]
            chord = _sub(p[wrist], origin)
            reach = hypot(*chord)
            if reach > high + 1e-10 or reach < low - 1e-10:
                return False
            changes[wrist], changes[fingers] = p[wrist], p[fingers]
            changes[elbow] = (p[elbow] if origin == p[shoulder] else
                              _bend(origin, _unit(chord), reach, hinge))
        return True

    return fit


def foot_sides(value):
    """Aceite também o controle conjunto das versões até a 0.12.2."""
    if isinstance(value, bool):
        return rig._SIDES if value else ()
    return tuple(value)


def read_feet(model):
    if "support_foot" in model:
        return (model["support_foot"],)
    return foot_sides(model.get("pin_feet", True))


def write_feet(model, sides):
    # Mantenha os arquivos de apoio duplo e sem apoio no formato original.
    model.pop("support_foot", None)
    model.pop("pin_feet", None)
    feet = foot_sides(sides)
    if len(feet) == 1:
        model["support_foot"] = feet[0]
    elif not feet:
        model["pin_feet"] = False


def _support(p, key, target, offsets=(0., 0.), hands=None, landings=None, feet=rig._SIDES):
    """Só as pernas de apoio limitam a altura da bacia. A perna livre segue o quadril."""
    legs = [(chain, _hinge(p, chain), offset) for chain, offset in zip(_LEG_CHAINS, offsets)
            if chain[0][:2] in feet]
    free = [k for chain in _LEG_CHAINS if chain[0][:2] not in feet for k in chain]
    center = p["pelvis"]
    delta = _sub(target, center) if key == "pelvis" else (0, 0, 0)
    if key in _HIPS:
        v = _sub(target, center)
        if hypot(*v) < _EPS:
            return {}
        axis, angle = _rotation(_unit(_sub(p[key], center)), _unit(v))
        bounds = tuple(min(a, b) - 1e-9 for a, b in zip(_COSINES, _posture(p)))

    def solve(t):
        dx, dy, dz = _mul(delta, t)
        changes = {}
        low, high = -float("inf"), float("inf")
        for (hip, knee, ankle, toe), (a, b, _, _), offset in legs:
            h = p[hip]
            if key in _HIPS:
                h = _add(center, _spin(_sub(h, center), axis, angle * t))
            changes[hip] = _add(h, (dx, 0, dz))
            for k in (ankle, toe):
                if landings is not None:
                    # No apoio realista, calcanhar e frente da sola já foram
                    # alinhados. Só a altura do tronco pode variar na busca.
                    changes[k] = landings[k]
                else:
                    changes[k] = _add(p[k], (0, offset * t, 0)) if offset else p[k]
            x, gap, z = _sub(changes[ankle], changes[hip])
            # Reserve uma leve flexão para que o joelho não troque de lado
            # na extensão. Uma perna já esticada mantém seu alcance original.
            old = _sub(p[ankle], p[hip])
            length = max(hypot(*old), (a + b) * .9995)
            span2 = length * length - x * x - z * z
            if span2 < -_EPS:
                return None
            span = sqrt(max(0., span2))
            # Pare antes de dobrar a perna sobre si mesma. A altura que serve
            # aos dois lados evita que o pé oposto escorregue ao inclinar a bacia.
            min_gap = min(old[1], .26 * (a + b))
            low = max(low, gap - span)
            high = min(high, gap + span, gap - min_gap)
        if low > high + _EPS:
            return None
        dy = max(low, min(high, dy))
        for k in rig._SPINE + _ARMS:
            changes[k] = _add(p[k], (dx, dy, dz))
        for k in free:
            before = p[k]
            if key in _HIPS:
                before = _add(center, _spin(_sub(before, center), axis, angle * t))
            changes[k] = _add(before, (dx, dy, dz))
        for (hip, knee, ankle, _), hinge, offset in legs:
            changes[hip] = _add(changes[hip], (0, dy, 0))
            v = _sub(changes[ankle], changes[hip])
            reach = hypot(*v)
            if reach < abs(hinge[0] - hinge[1]) - _EPS:
                return None
            changes[knee] = _bend(changes[hip], _unit(v), reach, hinge)
        if key in _HIPS and any(v < limit for v, limit in zip(_posture(changes), bounds)):
            return None
        return changes

    return _bounded(solve, hands=hands)


def sit_back(p, target, pin_hands=()):
    """Recuar a bacia com os dois joelhos e os dois pés no chão."""
    delta = _sub(target, p["pelvis"])
    forward = _hip_forward(p)
    if delta[1] <= 0. or _dot(delta, forward) > delta[1]:
        return None
    # As duas coxas precisam da mesma translação, conservando os dois
    # comprimentos. As soluções formam um círculo perpendicular à diferença
    # dos vetores das coxas. No caso simétrico, o eixo é a lateral da bacia.
    left, right = (_sub(p[h], p[k]) for h, k, _, _ in _LEG_CHAINS)
    lateral = _across(p, "hip")
    axis = _unit(_sub(left, right), lateral)
    if _dot(axis, lateral) < 0.:
        axis = _mul(axis, -1.)
    if _dot(axis, lateral) < .7:
        return None
    radius = hypot(*_rejection(left, axis))
    angle = min(radians(70), 1.4 * delta[1] / max(1., radius))
    def solve(t):
        shift = _sub(_spin(left, axis, t * angle), left)
        return {k: _add(p[k], shift) for k in rig._SPINE + _ARMS + _HIPS}
    return dict(p, **_bounded(solve, hands=_hand_support(p, pin_hands)))


def plant(points, offsets, pin_hands=()):
    """Leva cada sola ao piso usando o menor deslocamento possível do tronco."""
    p = {k: tuple(v) for k, v in points.items()}
    x, y, z = p["pelvis"]
    p.update(_support(p, "pelvis", (x, y + min(offsets), z), offsets, _hand_support(p, pin_hands)))
    return p


def move(points, key, x, y, z, locked=True, pin_feet=False, pin_hands=()):
    """Arraste no espaço do modelo, sempre relativo à pose do início do gesto."""
    p = {name: tuple(v) for name, v in points.items()}
    target = (x, y, z)
    if target == p[key] or not all(map(isfinite, target)):
        return p
    delta = _sub(target, p[key])
    hands = _hand_support(p, pin_hands) if locked else None
    # De quatro apoios, o tórax gira sobre a bacia e as mãos não saem do
    # chão. Na mesa, o tronco ainda desce junto com a pélvis.
    bow = key == "chest" and (not hands or _dot(_spine(p)[0], _hip_forward(p)) > .70)
    if hands and key == "chest" and not bow:
        # Com apoio, puxar o tórax baixa o corpo. A cintura permanece o pivô
        # para inclinar o tronco e a cabeça ainda pode girar livremente.
        key = "pelvis"
        target = _add(p[key], delta)
    if not locked:
        changes = _translate(p, (key,), delta)
    elif pin_feet and (key == "pelvis" or key in _HIPS):
        changes = _support(p, key, target, hands=hands, feet=foot_sides(pin_feet))
    elif key == "pelvis" and hands:
        def shift(t):
            d = _mul(delta, t)
            return {k: _add(v, d) for k, v in p.items()}

        changes = _bounded(shift, hands=hands)
    elif key == "pelvis":
        changes = _translate(p, p, delta)
    elif key in _PIVOTS:
        if bow or key == "waist":
            target = _lean_target(p, key, target)
        if bow:
            p.update(_bow(p, target, hands))
        pivot, keys = _PIVOTS[key]
        changes = _rotate(p, pivot, keys, target, key, hands)
    else:
        chain = _MEMBERS[key]
        index = chain.index(key)
        if index == 2:
            changes = _ik(p, chain, target)
        else:
            changes = _rotate(p, chain[index - 1], chain[index:], target)
    p.update(changes)
    return p


def on_table(points, sides):
    """Apoia as palmas escolhidas em um tampo horizontal à frente dos ombros."""
    p = {k: tuple(v) for k, v in points.items()}
    across = _sub(p["r_shoulder"], p["l_shoulder"])
    right = _unit((across[0], 0, across[2]), _RIGHT)
    front = (-right[2], 0, right[0])
    center = _mul(_add(p["l_shoulder"], p["r_shoulder"]), .5)
    arms = []
    for side in rig._SIDES:
        if side in sides:
            chain = _MEMBERS[side + "shoulder"]
            a, b, _, _ = _hinge(p, chain)
            arms.append((chain, a, b))
    if not arms:
        return None
    length = min(a + b for _, a, b in arms)
    level = min(p[chain[0]][1] for chain, _, _ in arms) + .69 * length
    base = _add(center, _mul(front, .62 * length))
    for (shoulder, elbow, wrist, fingers), a, b in arms:
        sign = -1 if shoulder.startswith("l_") else 1
        origin = p[shoulder]
        hand = _add(base, _mul(right, sign * (hypot(across[0], across[2]) / 2 + 12)))
        dest = (hand[0], level, hand[2])
        chord = _sub(dest, origin)
        reach = hypot(*chord)
        if not abs(a - b) + _EPS < reach < a + b - _EPS:
            return None
        axis = _unit(chord)
        # Abrir os cotovelos deixa o antebraço acima da borda do tampo.
        out = _sub(_mul(right, sign), _mul(front, .35))
        pole = _unit(_rejection(out, axis), _normal(axis))
        finger_length = hypot(*_sub(p[fingers], p[wrist]))
        p[elbow] = _bend(origin, axis, reach, (a, b, axis, pole))
        p[wrist] = dest
        p[fingers] = _add(dest, _mul(front, finger_length))
    if not valid(p):
        return None
    # O pulso fica oito unidades acima da face inferior da palma em body3d.
    table = [base[0], level + 8, base[2], atan2(right[2], right[0])]
    return p, table


def restore(points):
    """Remonta a pose com o tamanho dos ossos do molde, mantendo as direções possíveis."""
    p = preset()

    def aim(key, pivot):
        v = _sub(points[key], points[pivot])
        return _add(p[pivot], v)

    # Começar no centro libera espaço para girar. Só depois reposicionar a pélvis.
    for key in ("waist", "chest", "neck"):
        pivot = _PIVOTS[key][0]
        p = move(p, key, *aim(key, pivot))

    # Gire os dois lados juntos, sem desfazer a inclinação já recuperada.
    for name, pivot, upper, group in (("hip", "pelvis", "waist", _LEGS),
                                       ("shoulder", "chest", "neck", _CHEST)):
        axis = _unit(_sub(p[upper], p[pivot]))
        start = _unit(_rejection(_across(p, name), axis))
        end = _unit(_rejection(_across(points, name), axis), start)
        angle = atan2(_dot(_cross(start, end), axis), _dot(start, end))
        p.update(_turn(p, p[pivot], group, axis, angle))

    p = move(p, "head", *aim("head", "neck"))
    for chain in _CHAINS:
        for i in range(1, len(chain)):
            k, prev = chain[i], chain[i - 1]
            p.update(_rotate(p, prev, chain[i:], aim(k, prev)))
    return move(p, "pelvis", *points["pelvis"])


def flip(points, key):
    """Inverte apenas o cotovelo ou o joelho, com os dois extremos fixos."""
    p = {name: tuple(v) for name, v in points.items()}
    if key not in _MEMBERS:
        return p
    root, joint, end, _ = _MEMBERS[key]
    v = _sub(p[joint], p[root])
    chord = _sub(p[end], p[root])
    offset = _rejection(v, _unit(chord)) if hypot(*chord) > _EPS else v
    other = _sub(p[joint], _mul(offset, 2))
    if _inside(other):
        p[joint] = other
    return p
