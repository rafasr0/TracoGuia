"""Estudo de quatro figuras articuladas compartilhando o chão e a câmera."""

from math import dist, hypot

from tracoguia import floor3d, guides, rig3d


def _limb(points, side, directions, leg=False):
    """Orienta três ossos em sequência sem mudar suas medidas originais."""
    names = ("hip", "knee", "ankle", "foot") if leg else ("shoulder", "elbow", "wrist", "hand")
    chain = [side + joint for joint in names]
    pose = points
    for a, b, vector in zip(chain, chain[1:], directions):
        scale = dist(points[a], points[b]) / hypot(*vector)
        dest = tuple(v + scale * d for v, d in zip(pose[a], vector))
        pose = rig3d.move(pose, b, *dest, locked=False)
    return pose


def _seated():
    p = rig3d.move(rig3d.preset(), "pelvis", 300, 575, 0)
    p = rig3d.move(p, "head", 299, 258, -11)
    # Joelhos em profundidades próximas, com um pé recolhido e o outro à frente.
    p = _limb(p, "l_", ((-8, -7, 175), (0, 148, 78), (-11, 39, 81)), leg=True)
    p = _limb(p, "r_", ((11, 14, 175), (0, 132, -103), (14, 39, 81)), leg=True)
    p = _limb(p, "l_", ((-18, 125, -25), (13, 110, -39), (-12, 4, 57)))
    return _limb(p, "r_", ((32, 109, 58), (-48, 63, 88), (-18, 22, 50)))


def _standing(head):
    p = rig3d.move(rig3d.preset(), "head", *head)
    for side, sign in (("l_", -1), ("r_", 1)):
        p = _limb(p, side, ((sign * 5, 174, 16), (-sign, 166, -16), (sign * 29, 40, 71)), leg=True)
    return p


def _thinking():
    p = _standing((288, 96, 31))
    p = _limb(p, "l_", ((-18, 123, 32), (32, 91, 66), (0, 41, 37)))
    return _limb(p, "r_", ((1, 112, 65), (-52, -103, 10), (-31, -45, -6)))


def _akimbo():
    p = _standing((284, 96, 25))
    for side, sign in (("l_", -1), ("r_", 1)):
        p = _limb(p, side, ((sign * 62, 113, 13), (-sign * 68, 65, 66), (-sign * 46, 23, -26)))
    return p


def _crossed():
    p = _standing((293, 97, 30))
    p = _limb(p, "l_", ((-15, 108, 69), (112, -17, 12), (48, -22, -17)))
    return _limb(p, "r_", ((26, 80, 99), (-115, -22, 7), (-55, 5, -8)))


def example():
    def model(name, p, x, z, turn):
        return dict(name=name, points=p, x=x, y=0, z=z, turn=turn,
                    parts=guides.BODY.copy(), top=0, bottom=0, floor_level=floor3d.ground_y(p))

    return [
        model("Sentada de perfil", _seated(), -340, 245, 83),
        model("Mão no queixo", _thinking(), -112, -242, -13),
        model("Mãos na cintura", _akimbo(), 155, -132, -8),
        model("Braços cruzados", _crossed(), 410, 60, -21),
    ]
