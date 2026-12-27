"""Uma pose contém orientações, sem roupa, escala, medidas ou coordenadas de cena."""
from math import dist

from .i18n import tr
from . import body3d as v, rig3d


_EDGES = (("pelvis", "waist"), ("waist", "chest"), ("neck", "head")) + tuple(
    (a, b) for chain in rig3d._CHAINS for a, b in zip(chain, chain[1:]))
_KEYS = frozenset(end for _, end in _EDGES)
_INVALID = "A pose tem segmentos sem direção. Use Reparar pose em Ajustes da pose."
_EPS = 1e-7


def soles(points, measures):
    size = measures.get("foot", 100) / 100
    return tuple(max(v.foot_pads(points[s+"ankle"], points[s+"foot"], size))
                 for s in ("l_", "r_"))


def _direction(vector):
    if v.length(vector) < _EPS:
        raise ValueError(tr(_INVALID))
    return v.unit(vector)


def _axes(p):
    # Dois referenciais rígidos. Transportamos os triângulos dos ombros e da
    # bacia inteiros para não mudar as distâncias internas do destinatário.
    down = _direction(v.sub(p["chest"], p["neck"]))
    across = _direction(v.sub(p["r_shoulder"], p["l_shoulder"]))
    if v.length(v.cross(across, down)) < _EPS:
        raise ValueError(tr(_INVALID))
    chest = v.frame(down, across)
    right = _direction(v.sub(p["r_hip"], p["l_hip"]))
    middle = v.mix(p["l_hip"], p["r_hip"], .5)
    axis = v.sub(middle, p["pelvis"])
    if v.length(v.cross(right, axis)) < _EPS:
        axis = v.sub(p["pelvis"], p["waist"])
    front = _direction(v.cross(right, axis))
    return chest, (right, v.cross(front, right), front)


def capture(model):
    p = model.get("points")
    if not rig3d.valid(p):
        raise ValueError(tr(_INVALID))
    chest, hips = _axes(p)
    a, b = soles(p, model.get("proportions", {}))
    return dict(bones={end: _direction(v.sub(p[end], p[start])) for start, end in _EDGES},
                chest=chest[:2], hips=hips[:2], both_feet=abs(a - b) < .1)


def _unit_vector(row):
    return (isinstance(row, (list, tuple)) and len(row) == 3
            and all(type(n) in (int, float) and -1.001 <= n <= 1.001 for n in row)
            and abs(v.dot(row, row) - 1.) < _EPS)


def valid(pose):
    if (not isinstance(pose, dict) or set(pose) != {"bones", "chest", "hips", "both_feet"}
            or type(pose["both_feet"]) is not bool or not isinstance(pose["bones"], dict)
            or pose["bones"].keys() != _KEYS or not all(map(_unit_vector, pose["bones"].values()))):
        return False
    for key in ("chest", "hips"):
        axes = pose[key]
        if (not isinstance(axes, (list, tuple)) or len(axes) != 2 or not all(map(_unit_vector, axes))
                or abs(v.dot(*axes)) >= _EPS):
            return False
    return True


def _rotate(segment, basis, axes):
    new = v.frame(axes[1], axes[0])
    result = (0., 0., 0.)
    for src, dst in zip(basis, new):
        result = v.offset(result, dst, v.dot(segment, src))
    return result


def _place(points, level, measures, both_feet):
    low = max(soles(points, measures))
    # Deixar as solas na referência do modelo de destino, mesmo ao passar de
    # pernas curtas para longas. Uma pose muito alta pode exigir recentralizar.
    translation = []
    for i, (lo, hi) in enumerate(rig3d._LIMITS):
        start = lo - min(pos[i] for pos in points.values())
        end = hi - max(pos[i] for pos in points.values())
        if start > end or (i != 1 and (start > 0 or end < 0)):
            raise ValueError(tr("A pose excede o alcance deste manequim. Aplique uma pose mais compacta."))
        translation.append(max(start, min(end, level - low if i == 1 else 0.)))
    level = low + translation[1]
    out = {k: v.add(row, translation) for k, row in points.items()}
    if not rig3d.valid(out) or not -300 <= level <= 1150:
        raise ValueError(tr("A pose não cabe nos limites deste manequim."))
    if both_feet:
        offsets = tuple(level - y for y in soles(out, measures))
        if max(offsets) > 1e-5:
            out = rig3d.plant(out, offsets)
    return out, level


def transfer(pose, model):
    """Reconstrói a pose com os comprimentos atuais, inclusive os assimétricos."""
    p = model.get("points")
    if not valid(pose) or not rig3d.valid(p):
        raise ValueError(tr("Pose ou manequim inválido."))
    chest, hips = _axes(p)
    q = {"pelvis": tuple(p["pelvis"])}
    for a, b in _EDGES[:2]:
        q[b] = v.offset(q[a], v.unit(pose["bones"][b]), dist(p[b], p[a]))
    for center, basis, group in (("chest", chest, ("neck", "l_shoulder", "r_shoulder")),
                                 ("pelvis", hips, ("l_hip", "r_hip"))):
        axes = pose["chest" if center == "chest" else "hips"]
        for key in group:
            q[key] = v.add(q[center], _rotate(v.sub(p[key], p[center]), basis, axes))
    for a, b in _EDGES[2:]:
        q[b] = v.offset(q[a], v.unit(pose["bones"][b]), dist(p[b], p[a]))
    return _place(q, model["floor_level"], model.get("proportions", {}), pose["both_feet"])
