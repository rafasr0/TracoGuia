"""Moldes aproximados em torno dos volumes do manequim, antes da projeção."""

from .body3d import (
    cross, dot, frame, girth, mix, offset, ring, sub, torso_sections, unit,
)


def _loop(row):
    return [*row, row[0]]


def _piece(name, rings, lines):
    return dict(name=name, rings=rings, lines=lines)


def _between(start, end, t):
    return [mix(a, b, t) for a, b in zip(start, end)]


def _cover(section, extra):
    center, right, front, rx, rz = section
    return ring(center, right, front, rx + extra, rz + extra)


def _down(section):
    return unit(cross(section[2], section[1]))


def _limb(points, side, arm, short, coat, right, shape, ratios):
    """Transporta a orientação da seção até o punho ou a barra da calça."""
    keys = ('shoulder', 'elbow', 'wrist') if arm else ('hip', 'knee', 'ankle')
    base, bend, end = (points[side + name] for name in keys)
    first = unit(sub(bend, base))
    last = unit(sub(end, bend), first)
    middle = unit(mix(first, last, .5), first)
    width = ratios.get('arm_width' if arm else 'leg_width', 100) / 100
    if arm:
        size = 29 if coat else 25
        cap = -23 * ratios.get('upper_arm', 100) / 100
        profile = [(offset(base, first, cap), first, 11, 11),
                   (base, first, size, size + 1),
                   (mix(base, bend, .33), first, size, size)]
        cuff = 19 if coat else 13
        if short:
            profile.append((mix(base, bend, .52), first, 26, 26))
        else:
            profile += [(bend, middle, size - 5, size - 4),
                        (mix(bend, end, .36), last, size - 3, size - 3),
                        (mix(bend, end, .90), last, cuff + 2, cuff + 1),
                        (end, last, cuff, cuff)]
        cuts = [('upper_arm', t) for t in (-.16, .12, .33)]
        if short:
            cuts.append(('upper_arm', .46))
        else:
            cuts.extend(('forearm', t) for t in (.04, .26, .9, 1.04))
            if girth(shape, 'upper_arm', .46) > 0:
                profile.insert(3, (mix(base, bend, .47), first, size, size + 2))
                cuts.insert(3, ('upper_arm', .46))
    else:
        profile = [(base, first, 35, 39),
                   (mix(base, bend, .21), first, 39, 42)]
        if short:
            profile.append((mix(base, bend, .54), first, 36, 36))
        else:
            profile += [(mix(base, bend, .75), first, 29, 30),
                        (bend, middle, 25, 26),
                        (mix(bend, end, .35), last, 26, 27),
                        (mix(bend, end, .8), last, 21, 21),
                        (end, last, 20, 20)]
        cuts = [('thigh', t) for t in (.02, .22, .54 if short else .64)]
        if not short:
            cuts.extend(('shin', t) for t in (.02, .27, .8, 1.04))
        if shape[2] > 0:
            profile.insert(2, (mix(base, bend, .38), first, 40, 43))
            cuts.insert(2, ('thigh', .38))
    rows = []
    for (center, direction, rx, rz), (part, t) in zip(profile, cuts):
        delta = girth(shape, part, t) if any(shape) else 0
        if part == 'shin' and t == .27:
            delta += max(0, shape[2]) * .04
        right, _, front = frame(direction, right)
        rows.append(ring(center, right, front, (rx + delta) * width, (rz + delta) * width))
    lines = [_loop(rows[-1]), _loop(_between(rows[-1], rows[-2], .29))]
    if not arm:
        index = 8 if side == 'l_' else 0
        lines.append([row[index] for row in rows[1:]])
    return _piece(side + ('sleeve' if arm else 'leg'), rows, lines)


def _strap(sections, rim, side, width):
    """Faixa estreita sobre o ombro, da frente até as costas."""
    left = side == 'l_'
    start, finish = (6, 10) if left else (2, 14)
    center, right, front, rx, depth = sections[1]
    peak = offset(center, right, rx * (-.76 if left else .76))
    down = _down(sections[1])
    front_tip = offset(rim[start], down, 4)
    back_tip = offset(rim[finish], down, 4)
    centers = [front_tip,
               offset(offset(peak, front, depth-2), down, 10),
               offset(offset(peak, front, depth*19/31), down, 0),
               offset(peak, down, -3),
               offset(offset(peak, front, -depth*19/31), down, 0),
               offset(offset(peak, front, 2-depth), down, 10),
               back_tip]
    rows = []
    for i, point in enumerate(centers):
        tangent = sub(centers[min(i + 1, len(centers) - 1)], centers[max(i - 1, 0)])
        u, _, normal = frame(tangent, right)
        rows.append(ring(point, u, normal, width, 2.5))
    return _piece(side + 'strap', rows, [[row[k] for row in rows] for k in (0, 8)])


def _top(points, sections, top, bottom, shape, ratios):
    straps = top in (1, 5, 6)
    coat = top == 4
    parts = []
    lines = []
    if straps:
        # Traça recortes diferentes no mesmo volume. Os índices 4 e 12
        # ficam no centro da frente e das costas, respectivamente.
        shoulder = _cover(sections[2], 2)
        chest = _cover(sections[3], 3)
        dip, cut = (.36, .90) if top == 6 else (.53, .67)
        dips = (.91, .53, .17, dip, cut, dip, .17, .53,
                .91, .53, .17, .30, .46, .30, .17, .53)
        rim = [mix(a, b, t) for a, b, t in zip(shoulder, chest, dips)]
        rows = [rim, chest, _cover(sections[4], 3), _cover(sections[5], 4)]
        lines.append(_loop(rim))
        strap = (9 if top == 6 else 12) * (ratios.get('shoulders', 100) / 100) ** .5
        for side in ('l_', 'r_'):
            parts.append(_strap(sections, rim, side, strap))
        if top == 5:
            rows.extend(_cover(section, 3) for section in sections[6:8])
            # Convergência das duas cavas sem separar frente e costas.
            for index, width in ((8, 33), (9, 12)):
                center, right, front, _, depth = sections[index]
                rows.append(ring(center, right, front, width * ratios.get('hips', 100) / 100, depth + 3))
            for k in (0, 8):
                lines.append([row[k] for row in rows[-3:]])
            lines.append(_loop(rows[-1]))
    else:
        margins = (5, 9, 9, 12, 17, 22, 15, 10) if coat else (4, 5, 5, 7, 9, 12)
        rows = [_cover(section, extra) for section, extra in zip(sections, margins)]
        if coat:
            for step in (-1, 1):
                lines.append([rows[0][4 + 2 * step], rows[1][4 + 2 * step],
                              rows[2][4 + step], rows[3][4]])
                lines.append([rows[1][4 + 2 * step], rows[2][4 + 2 * step],
                              mix(rows[2][4 + step], rows[3][4 + step], .48), rows[3][4]])
            lines.append([row[4] for row in rows[3:]])
        else:
            # A frente da gola desce no centro. A segunda seção acompanha
            # o recorte para manter os quadriláteros na mesma orientação.
            for k in (3, 5):
                rows[0][k] = mix(rows[0][k], rows[1][k], .58)
                rows[1][k] = mix(rows[1][k], rows[2][k], .32)
            rows[0][4] = mix(rows[1][4], rows[2][4], .66)
            rows[1][4] = mix(rows[0][4], rows[2][4], .75)
            collar = _between(rows[0], rows[1], .32)
            lines.append(_loop(collar))
        lines.append(_loop(rows[0]))
        for side in ('l_', 'r_'):
            parts.append(_limb(points, side, True, top == 2, coat, sections[2][1], shape, ratios))
    if top not in (4, 5, 6) and bottom == 0:
        rows.append(_cover(sections[6], 5 if straps else 10))
    if top != 5:
        lines.append(_loop(rows[-1]))
        if top != 6:
            lines.append(_loop(_between(rows[-1], rows[-2], .16)))
    return [_piece('shirt', rows, lines), *parts]


def _skirt(points, sections, long, dress, shape, ratios):
    start = _cover(sections[5], 4)
    hip = _cover(sections[7], 10)
    rows = [start, _cover(sections[6], 7), hip]
    lines = [_loop(start)]
    if not dress:
        lines.append(_loop(_between(start, rows[1], .37)))
    right = sections[7][1]
    down = _down(sections[7])
    previous = sections[7][0]
    leg_width = ratios.get('leg_width', 100) / 100
    # A barra deve acomodar as pernas tanto em largura quanto em profundidade.
    stops = [('hip', 'knee', .99 if dress or long else .63, 57 if dress else 48)]
    if long:
        stops.append(('knee', 'ankle', .82, 76))
    for a, b, t, ease in stops:
        left, other = (mix(points[side + a], points[side + b], t) for side in ('l_', 'r_'))
        center, spread = mix(left, other, .5), sub(other, left)
        axis = unit(sub(center, previous), down)
        right, _, front = frame(mix(down, axis, .48), right)
        rx = max(sections[7][3] + 15, abs(dot(spread, right)) / 2 + ease)
        rz = max(65, abs(dot(spread, front)) / 2 + ease)
        if any(shape) or leg_width > 1:
            room = max(0, girth(shape, 'thigh' if a == 'hip' else 'shin', t))
            room = room * leg_width + max(0, leg_width - 1) * 34
            rx = max(rx, abs(dot(spread, right)) / 2 + ease + room)
            rz = max(rz, sections[7][4] + 10, abs(dot(spread, front)) / 2 + ease + room)
        rows.append(ring(center, right, front, rx, rz))
        previous = center
    lines += [_loop(rows[-1]), _loop(_between(rows[-1], rows[-2], .07))]
    for k in (3, 5, 11, 13):
        lines.append([row[k] for row in rows[1:]])
    return _piece('dress' if dress else 'skirt', rows, lines)


def _pants(points, sections, long, shape, ratios):
    rows = [_cover(section, 5) for section in sections[5:10]]
    lines = [_loop(rows[0]), _loop(_between(rows[0], rows[1], .38)),
             [row[4] for row in rows]]
    for step in (-1, 1):
        lines.append([rows[1][4 + step], rows[2][4 + 2 * step], rows[2][4 + 3 * step]])
    hip = _piece('pants', rows, lines)
    legs = [_limb(points, side, False, not long, False, sections[7][1], shape, ratios)
            for side in ('l_', 'r_')]
    return [hip, *legs]


def build(points, top, bottom, shape=(0, 0, 0), proportions=()):
    """Usa os mesmos índices do seletor de roupas das guias 2D."""
    if not top and not bottom:
        return []
    ratios = dict(proportions)
    sections = torso_sections(points, shape, ratios)
    parts = _top(points, sections, top, bottom, shape, ratios) if top else []
    if top == 6:
        parts.append(_skirt(points, sections, False, True, shape, ratios))
    elif top != 5:
        if bottom in (1, 2):
            parts.extend(_pants(points, sections, bottom == 2, shape, ratios))
        elif bottom in (3, 4):
            parts.append(_skirt(points, sections, bottom == 4, False, shape, ratios))
    return parts
