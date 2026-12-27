"""Limites de pose para desenho. São aproximações para um esqueleto de 21 pontos.

O modo Realista mede os gestos nos referenciais do tórax e da bacia, antes
da projeção. Não há marcadores de torção no antebraço nem nos dedos.
"""
from math import acos, asin, degrees
from typing import NamedTuple

from . import body3d as v, rig3d


class Limit(NamedTuple):
    joint: str
    reason: str


def _degrees(cosine):
    return degrees(acos(max(-1., min(1., cosine))))


def _angle(u, w):
    return _degrees(v.dot(u, w))


def excess(p):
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
    hips = v._across(p, "hip", v.sub(p["pelvis"], p["waist"]))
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
            check(end, "flexão", _angle(w, e), 86)
        else:
            # A perna aberta gira o plano da dobra para fora. O joelho deve
            # continuar acompanhando a coxa, mesmo em uma passada de perfil.
            opening = .85 * asin(min(1., max(0., outer)))
            lateral = rig3d._spin(right, down, side * opening)
            preferred = v.cross(u, lateral)
            cone = 74 + 9*max(0., outer)
            angle = _angle(w, e)
            check(end, "flexão", angle, 121)
            check(end, "extensão", 180 - angle, 166)
            check(end, "giro", _angle(e, v.unit(v.cross(lateral, w), front)), 98)
        # Um membro quase reto não tem um plano de dobra bem definido.
        # Perto da extensão, limite o desvio em vez de travar na singularidade.
        if v.length(preferred) > 1.e-5 and flex > 2.:
            deviation = _angle(v.unit(bend), v.unit(preferred))
            check(joint, "sentido da dobra", min(flex - 2., deviation - cone), 0.)
    return issues


def follow_tip(original, points, end, floor):
    """A palma acompanha o antebraço. O pé acompanha a canela ao sair do chão."""
    _, joint, _, tip = rig3d._MEMBERS[end]
    before = v.unit(v.sub(original[end], original[joint]))
    after = v.unit(v.sub(points[end], points[joint]))
    fingers = v.sub(original[tip], original[end])
    axis, angle = rig3d._rotation(before, after)
    if tip.endswith("foot"):
        # A sola fica livre gradualmente. Nos movimentos do quadril a
        # cinemática dos apoios já mantém os dois controles do pé parados.
        lift = floor - max(points[tip][1] + 6, points[end][1] + 42)
        angle *= min(1., max(0., lift / max(1., v.length(fingers))))
    dest = v.add(points[end], rig3d._spin(fingers, axis, angle))
    if not rig3d._inside(dest):
        return points
    return dict(points, **{tip: dest})


def hint(limit):
    key = limit.joint
    name = rig3d.LABELS[key]
    if limit.reason == "sentido da dobra":
        tip = "Mova o tornozelo para dobrar o joelho." if key.endswith("knee") else "Mova o pulso para dobrar o cotovelo."
        return name + " no limite da dobra. " + tip
    if key.endswith(("wrist", "ankle")):
        tip = "Ajuste a ponta da mão." if key.endswith("wrist") else "Ajuste a ponta do pé."
    elif key.endswith(("elbow", "knee")):
        tip = "Afaste o pulso do ombro." if key.endswith("elbow") else "Afaste o tornozelo do quadril."
    elif key in ("neck", "head", "chest", "waist", "pelvis"):
        tip = "Distribua o movimento pelo tronco."
    else:
        tip = "Tente outra direção."
    return "%s no limite de %s. %s" % (name, limit.reason, tip)
