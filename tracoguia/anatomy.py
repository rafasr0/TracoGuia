"""Limites de pose para desenho. São aproximações para um esqueleto de 21 pontos.

O modo Realista mede os gestos nos referenciais do tórax e da bacia, antes
da projeção. Não há marcadores de torção no antebraço nem nos dedos.
"""
from math import acos, asin, degrees, sqrt
from typing import NamedTuple

from .i18n import tr
from . import body3d as v, rig3d


class Limit(NamedTuple):
    joint: str
    reason: str


def _degrees(cosine):
    return degrees(acos(max(-1., min(1., cosine))))


def _angle(u, w):
    return _degrees(v.dot(u, w))


def _clip_toe(a, b, floor, size, previous=None):
    """A ponta descreve uma esfera. Encontre a inclinação até o contato."""
    if max(v.foot_pads(a, b, size)) <= floor + 1.e-6:
        return b
    x, dy, z = v.sub(b, a)
    radius = v.length((x, dy, z))
    flat = v.flat_foot(radius, size)
    if flat is None or a[1] + flat[2] > floor + 1.e-6:
        # Nem a sola plana cabe. O limitador vai reter a perna inteira.
        return b
    # Na vertical não existe azimute. Reutilize o rumo anterior inclusive
    # quando os dedos apontam para trás numa pose de joelhos.
    old = (previous[0], 0., previous[2]) if previous else v.Z
    azimuth = v.unit((x, 0., z), v.unit(old, v.Z))

    def at(drop):
        span = sqrt(max(0., radius*radius - drop*drop))
        return v.offset(v.offset(a, v.Y, drop), azimuth, span)

    low, high = flat[0], dy
    for _ in range(24):
        mid = (low + high) / 2
        if max(v.foot_pads(a, at(mid), size)) <= floor:
            low = mid
        else:
            high = mid
    return at(low)


def floor_target(p, key, target, floor, size):
    """Deslize o controle no piso sem perder o movimento lateral da caneta."""
    _, _, end, tip = rig3d._MEMBERS[key]
    a, b = p[end], p[tip]
    level = max(v.foot_pads(a, b, size))
    if key == end:
        # No ar o pé ainda vai girar com a canela. O contato é medido
        # depois dessa rotação, quando a nova altura da sola é conhecida.
        if level < floor - 1.e-5:
            return target
        return (target[0], min(target[1], a[1] + max(0., floor - level)), target[2])
    # Mantenha a liberdade de giro mesmo que o alvo esteja abaixo do piso.
    radius = v.length(v.sub(b, a))
    direction = v.sub(target, a)
    if v.length(direction) < 1.e-8:
        return target
    dest = v.offset(a, v.unit(direction), radius)
    adjusted = _clip_toe(a, dest, max(floor, level), size, v.sub(b, a))
    return target if adjusted == dest else adjusted


def slide_free_leg(q, support, floor, size, pins, previous=None):
    """Na descida da bacia a perna livre pode tocar o piso sem virar outra âncora."""
    free = "r_" if support == "l_" else "l_"
    _, knee, ankle, toe = rig3d._MEMBERS[free + "hip"]
    if any(k in pins for k in (knee, ankle, toe)):
        return q
    if previous is not None:
        # Durante o arraste evite saltos em poses que já atravessavam o piso.
        floor = max(floor, *v.foot_pads(previous[ankle], previous[toe], size))
    excess_y = max(v.foot_pads(q[ankle], q[toe], size)) - floor
    if excess_y <= 1.e-7:
        return q
    # Preserve o deslocamento horizontal e a orientação do pé. A dobra
    # da perna absorve somente a parte do movimento que entraria no chão.
    return rig3d.move(q, ankle, *v.offset(q[ankle], v.Y, -excess_y))


def kneeling(p, side, floor=None):
    """Canela recolhida atrás do joelho, quase paralela ao chão."""
    knee = p[side+"knee"]
    # Uma pose inteira pode vir enterrada. Só descarte um joelho alto
    # demais, nunca o apoio que será trazido de volta para cima da grade.
    if floor is not None and floor - knee[1] > 75.:
        return False
    shin = v.unit(v.sub(p[side+"ankle"], knee))
    right = v.sub(p["r_hip"], p["l_hip"])
    forward = v.unit(v.cross(right, v.Y), v.Z)
    thigh = v.unit(v.sub(knee, p[side+"hip"]))
    # Em canelas curtas e finas o calcanhar apoiado fica acima do joelho.
    return (-.34 < shin[1] < .26 and v.dot(shin, forward) < -.76
            and thigh[1] > .35 and v.dot(thigh, shin) < .5)


def knee_floor(p, floor, shape, width):
    """Perto do piso teste a superfície da perna, inclusive com outras medidas."""
    issues = {}
    for side in ("l_", "r_"):
        knee = side + "knee"
        if floor - p[knee][1] < 90.:
            depth = v.leg_bottom(p, side, shape, width) - floor
            if depth > 1.e-5:
                issues[Limit(knee, "piso")] = depth
    return issues


def upper_floor(p, floor, shape, measures):
    """Teste o volume que pode tocar a grade, inclusive cotovelos e dedos."""
    parts = []
    if floor - p["head"][1] < 120.:
        parts.append("head")
    if floor - max(p[k][1] for k in ("neck", "chest", "waist", "pelvis")) < 150.:
        parts.append("torso")
    for side in ("l_", "r_"):
        if floor - max(p[k][1] for k in rig3d._MEMBERS[side+"shoulder"]) < 68.:
            parts.append(side+"arm")
    issues = {}
    if parts:
        for mesh in v.build(p, parts, shape, measures):
            depth = max(pt[1] for row in mesh["rings"] for pt in row) - floor
            if depth <= 1.e-5:
                continue
            name = mesh["name"]
            joint = name.replace("torso", "chest").replace("upper_arm", "elbow").replace("forearm", "wrist")
            issues[Limit(joint, "piso")] = depth
    return issues


def excess(p, floor=None, size=1., support=False, *, limit_ankles=True):
    """Retorne apenas excessos, separados por ponto e tipo de movimento.

    Uma pose importada fora dos limites pode voltar aos poucos. Só o aumento
    de um excesso é bloqueado durante o gesto.
    """
    issues = {}

    def check(joint, reason, value, maximum):
        if value > maximum + 1.e-6:
            issues[Limit(joint, reason)] = value - maximum

    # Inclinação da coluna, dobra entre segmentos, inclinação da bacia e
    # torção relativa entre ombros e quadris. O giro da figura é independente.
    spine = (("waist", "inclinação", 41), ("chest", "flexão", 28),
             ("neck", "inclinação", 25), ("head", "inclinação", 43),
             ("pelvis", "giro", 49), ("pelvis", "inclinação", 32),
             ("chest", "torção", 48))
    for (joint, reason, maximum), cosine in zip(spine, rig3d._posture(p)):
        check(joint, reason, _degrees(cosine), maximum)

    torso = v._across(p, "shoulder", v.sub(p["chest"], p["neck"]))
    hips = v._across(p, "hip", v.Y)
    for root, joint, end, tip in rig3d._CHAINS:
        arm = root.endswith("shoulder")
        side = -1 if root.startswith("l_") else 1
        right, down, front = torso if arm else hips
        u = v.unit(v.sub(p[joint], p[root]))
        w = v.unit(v.sub(p[end], p[joint]))
        e = v.unit(v.sub(p[tip], p[end]))
        outer, low, ahead = side*v.dot(u, right), v.dot(u, down), v.dot(u, front)
        # A elevação à frente e a abertura lateral admitem mais movimento
        # que a extensão para trás ou o cruzamento da linha central.
        check(root, "extensão", _degrees(ahead), 145 if arm else 133)
        check(root, "cruzamento", _degrees(outer), 142 if arm else 127)
        check(root, "elevação", _degrees(low), 174 if arm else 137)

        flex = _angle(u, w)
        check(joint, "flexão", flex, 148 if arm else 150)
        bend = rig3d._rejection(w, u)
        if arm:
            # A rotação do ombro permite apoiar as duas mãos, cruzar os braços
            # ou levantar o braço. Em repouso o cotovelo dobra para a frente.
            preferred = v.cross(right, u)
            cone = 92 + 41*max(0., outer) + 25*max(0., -low)
            # Com o cotovelo à frente e a mão vindo para dentro, o ombro
            # pode girar para cruzar os braços. A folga não se aplica à
            # extensão para trás nem a um antebraço virado para fora.
            inward = max(0., -side * v.dot(v.unit(bend), right))
            cone = min(150., cone + 26 * max(0., ahead) * inward)
            # Uma palma plana pode sustentar um antebraço quase vertical.
            check(end, "flexão", _angle(w, e), 96)
        else:
            # A perna aberta gira o plano da dobra para fora. O joelho deve
            # continuar acompanhando a coxa, mesmo em uma passada de perfil.
            opening = .85 * asin(min(1., max(0., outer)))
            lateral = rig3d._spin(right, down, side * opening)
            preferred = v.cross(u, lateral)
            cone = 74 + 9*max(0., outer)
            if floor is not None:
                height = floor - max(v.foot_pads(p[end], p[tip], size))
                if support:
                    check(end, "piso", -height, 0.)
                    # Ao levantar de uma pose ajoelhada, a ponta apoiada
                    # atrás não pode continuar invertida com a canela de pé.
                    if not limit_ankles and height < 5. and w[1] > .5:
                        facing = v.unit(v.cross(right, v.Y), v.Z)
                        check(end, "apoio", -v.dot(e, facing), 0.)
        if not arm and limit_ankles:
            angle = _angle(w, e)
            check(end, "flexão", angle, 121)
            check(end, "extensão", 180 - angle, 166)
            # O ângulo entre a canela e o pé mede a flexão, mas esconde
            # a torção quando o pé fica quase paralelo à canela. Compare
            # as direções no plano perpendicular ao osso.
            forward = v.unit(v.cross(lateral, w), front)
            toes = v.unit(rig3d._rejection(e, w), forward)
            check(end, "giro", _angle(toes, forward), max(62., min(85., 115. - 2*flex)))
            # Quando o joelho dobra, o plano da coxa com a canela indica
            # a frente da perna. Quase reta, essa referência é instável.
            knee = v.unit(rig3d._rejection(u, w), forward)
            check(end, "alinhamento", _angle(toes, knee), max(64., 180. - 4*flex))
            # Numa passada, compare o rumo dos dedos com a frente da
            # bacia. Quando o pé aponta para baixo, a projeção perde valor.
            facing = v.unit(v.cross(right, v.Y), v.Z)
            folded = kneeling(p, root[:2], floor)
            if folded:
                facing = v.mul(facing, -1.)
            heading = v.unit((e[0], 0., e[2]), facing)
            yaw = _angle(heading, facing)
            over = yaw - (84. + 360.*max(0., abs(e[1]) - .6))
            if floor is not None:
                # Em apoio, alinhe os dedos também ao plano de dobra do
                # joelho. Essa referência desaparece na extensão completa.
                pole = v.cross(v.Y, v.cross(u, w))
                if folded:
                    pole = v.mul(pole, -1.)
                turn = _angle(heading, v.unit(pole, facing))
                allowance = max(42., 180. - 245.*v.length(pole))
                # Na ponta do pé, não use o rumo de uma projeção quase nula.
                release = 2*max(0., height) + 600.*max(0., abs(e[1]) - .78)
                over = max(over, max(yaw - 70., turn - allowance) - release)
            check(end, "direção", over, 0.)
        # Um membro quase reto não tem um plano de dobra bem definido.
        # Perto da extensão, limite o desvio em vez de travar na singularidade.
        if v.length(preferred) > 1.e-5 and flex > 2.:
            deviation = _angle(v.unit(bend), v.unit(preferred))
            check(joint, "sentido da dobra", min(flex - 2., deviation - cone), 0.)
    return issues


def toe_direction(p, key, level):
    """A ponta sozinha não pode dar a volta pela vertical da canela."""
    _, knee, ankle, _ = rig3d._MEMBERS[key]
    folded = kneeling(p, key[:2], level)
    shin = v.unit(v.sub(p[ankle], p[knee]))
    if not folded and shin[1] <= .5:
        return 0.
    x, _, z = v.sub(p[key], p[ankle])
    heading = v.unit((x, 0., z), v.Z)
    front = rig3d._hip_forward(p)
    return _angle(heading, v.mul(front, -1.) if folded else front) - 89.


def wrist_target(p, wrist, target, level):
    """Para alcançar o piso, aproxime a mão do ombro o mínimo necessário."""
    x, y, z = target
    goal = (x, min(y, level), z)
    if y < level - 24.:
        return goal
    chain = rig3d._MEMBERS[wrist]
    a, b = rig3d._hinge(p, chain)[:2]
    sx, sy, sz = p[chain[0]]
    radius2 = (.9995 * (a + b))**2 - (level - sy)**2
    horizontal2 = (x - sx)**2 + (z - sz)**2
    if not 0. < radius2 < horizontal2:
        return goal
    reach = sqrt(radius2 / horizontal2)
    near = (sx + (x - sx) * reach, goal[1], sz + (z - sz) * reach)
    return v.mix(goal, near, min(1., 1. - (level - y) / 24.))


def _palm(original, points, wrist, dest, floor):
    """Estenda os dedos ao aproximar o pulso do piso, sem encurtar a mão."""
    origin = points[wrist]
    free = max(0., floor - origin[1] - 8.)
    fingers = v.sub(dest, origin)
    length = v.length(fingers)
    if length < 1.e-6 or fingers[1] <= free:
        return dest
    right = v.sub(points["r_shoulder"], points["l_shoulder"])
    forward = v.unit(v.cross(right, v.Y), v.Z)
    heading = v.unit((fingers[0], 0., fingers[2]), forward)
    if original[wrist][1] < floor - 9.:
        # Uma mão pendente não tem azimute confiável. Oriente-a aos poucos
        # para a frente. Ao deslizar um apoio já feito, conserve seu rumo.
        heading = v.unit(v.mix(heading, forward, 1. - free / length), forward)
    else:
        old = v.sub(original[wrist[:2]+"hand"], original[wrist])
        heading = v.unit((old[0], 0., old[2]), heading)
    return v.offset(v.offset(origin, heading, sqrt(max(0., length*length - free*free))), v.Y, free)


def follow_tip(original, points, end, floor, size=1., support=False):
    """A palma acompanha o antebraço. O pé acompanha a canela ao sair do chão."""
    _, joint, _, tip = rig3d._MEMBERS[end]
    before = v.unit(v.sub(original[end], original[joint]))
    after = v.unit(v.sub(points[end], points[joint]))
    fingers = v.sub(original[tip], original[end])
    axis, angle = rig3d._rotation(before, after)
    if tip.endswith("foot"):
        # A sola fica livre gradualmente. Nos movimentos do quadril a
        # cinemática dos apoios já mantém os dois controles do pé parados.
        # A altura inicial também conta. Ao baixar o tornozelo, desfaça a
        # rotação da subida antes de verificar a direção e o contato no piso.
        lift = floor - min(max(v.foot_pads(p[end], p[tip], size))
                           for p in (original, points))
        angle *= min(1., max(0., lift / max(1., v.length(fingers))))
    dest = v.add(points[end], rig3d._spin(fingers, axis, angle))
    if tip.endswith("hand") and floor is not None:
        dest = _palm(original, points, end, dest, floor)
    if support and tip.endswith("foot"):
        dest = _clip_toe(points[end], dest, floor, size, fingers)
    if not rig3d._inside(dest):
        return points
    return dict(points, **{tip: dest})


def hint(limit):
    key = limit.joint
    name = tr(rig3d.LABELS[key])
    if limit.reason == "projeção":
        return tr("Limite do giro na tela. Para ver o pé de lado, gire a câmera. Para ajoelhar, escolha Pose inicial → De joelhos.")
    if limit.reason == "apoio":
        return tr("Pé recolhido. Use Pés no chão para alinhar os dedos antes de levantar mais a bacia.")
    if limit.reason == "submerso":
        return tr("Tornozelo abaixo da grade. Use Pés no chão ou suba o tornozelo antes de girar a ponta.")
    if limit.reason == "piso":
        if key.endswith("knee"):
            return name + tr(" no chão. Use Pés no chão para recolher os pés.")
        if key.endswith("ankle"):
            return name + tr(" no chão. Levante o tornozelo para apontar o pé para baixo.")
        if key.endswith(("wrist", "hand")):
            return name + tr(" no chão. Em Apoios, fixe a mão para dobrar o cotovelo ao baixar o tronco.")
        return name + tr(" no chão. Mova o ponto para o lado ou para cima.")
    if key.endswith("ankle") and limit.reason in ("giro", "alinhamento", "direção"):
        return name + tr(" no limite do giro. Para recuar a perna, arraste o tornozelo.")
    if limit.reason == "sentido da dobra":
        tip = tr("Mova o tornozelo para dobrar o joelho.") if key.endswith("knee") else tr("Mova o pulso para dobrar o cotovelo.")
        return name + tr(" no limite da dobra. ") + tip
    if key.endswith(("wrist", "ankle")):
        tip = tr("Ajuste a ponta da mão.") if key.endswith("wrist") else tr("Ajuste a ponta do pé.")
    elif key.endswith(("elbow", "knee")):
        tip = tr("Afaste o pulso do ombro.") if key.endswith("elbow") else tr("Afaste o tornozelo do quadril.")
    elif key in ("neck", "head", "chest", "waist", "pelvis"):
        tip = tr("Distribua o movimento pelo tronco.")
    else:
        tip = tr("Tente outra direção.")
    return tr("%s no limite de %s. %s") % (name, tr(limit.reason), tip)
