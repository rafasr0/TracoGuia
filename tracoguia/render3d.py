"""Projeção de volumes articulados e extração dos contornos visíveis do ponto de vista atual."""
from collections import defaultdict
from math import ceil, hypot, sqrt

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from . import body3d, clothes3d, floor3d
from .camera import Camera

_CELL = 20


def _area(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


class Visibility:
    """Agrupa por região os triângulos que podem ocultar uma linha."""
    def __init__(self, orthographic=False):
        self.cells = defaultdict(list)
        self.orthographic = orthographic

    def add(self, a, b, c, owner=None, det=None):
        if det is None:
            det = _area(a, b, c)
        if abs(det) < .0001:
            return
        ax, ay, az = a
        bx, by, bz = b
        cx, cy, cz = c
        # Coordenadas baricêntricas no plano da imagem e profundidade perspectiva.
        if self.orthographic:
            da, db, dc = az, bz, cz
        else:
            da, db, dc = (1 / max(25., Camera.distance - v) for v in (az, bz, cz))
        tri = (max(az, bz, cz), ax, ay, (cy - ay) / det, (ax - cx) / det,
               (ay - by) / det, (bx - ax) / det, da, db - da, dc - da, owner)
        xmin, xmax = int(min(ax, bx, cx) // _CELL), int(max(ax, bx, cx) // _CELL)
        ymin, ymax = int(min(ay, by, cy) // _CELL), int(max(ay, by, cy) // _CELL)
        for j in range(max(-1, ymin), min(43, ymax) + 1):
            for i in range(max(-16, xmin), min(46, xmax) + 1):
                self.cells[i, j].append(tri)

    def hidden(self, x, y, z, tolerance, ignore=()):
        near = z + tolerance
        depth = near if self.orthographic else 1 / max(1, Camera.distance - near)
        for cap, ax, ay, m, n, p, q, da, db, dc, owner in self.cells.get((int(x // _CELL), int(y // _CELL)), ()):
            if cap <= near or owner in ignore:
                continue
            dx, dy = x - ax, y - ay
            u = m * dx + n * dy
            if u < 0 or u > 1:
                continue
            v = p * dx + q * dy
            if 0 <= v <= 1 - u and da + db * u + dc * v > depth:
                return True
        return False

    def path(self, edges, tolerance, ignore=()):
        result = QPainterPath()
        for a, b in edges:
            x, y, z = a
            dx, dy, dz = b[0] - x, b[1] - y, b[2] - z
            length = hypot(dx, dy)
            if length < .05:
                continue
            steps = max(1, ceil(length / 4), ceil(abs(dz) / 24))
            start = None
            for i in range(steps):
                t = (i + .5) / steps
                if self.hidden(x + dx * t, y + dy * t, z + dz * t, tolerance, ignore):
                    if start is not None:
                        result.moveTo(x + dx * start, y + dy * start)
                        result.lineTo(x + dx * i / steps, y + dy * i / steps)
                        start = None
                elif start is None:
                    start = i / steps
            if start is not None:
                result.moveTo(x + dx * start, y + dy * start)
                result.lineTo(b[0], b[1])
        return result


def _faces(rings):
    # As duas tampas têm orientações opostas.
    yield rings[0]
    yield rings[-1][::-1]
    for first, second in zip(rings, rings[1:]):
        for i in range(len(first)):
            yield first[i-1], second[i-1], second[i], first[i]


def _light(face):
    x, y, z = face[0]
    bx, by, bz = face[1]
    cx, cy, cz = face[-1]
    bx -= x
    by -= y
    bz -= z
    cx -= x
    cy -= y
    cz -= z
    nx, ny, nz = by*cz - bz*cy, bz*cx - bx*cz, bx*cy - by*cx
    length = sqrt(nx*nx + ny*ny + nz*nz) or 1
    exposure = (-.48*nx - .60*ny + .64*nz) * (1 if nz > 0 else -1) / length
    return min(1, max(0, .35 + .65 * exposure))


def _collect(parts, camera, clothing, shaded, occlusion, solid, owner):
    """Acumula os triângulos antes de decidir quais contornos ficam visíveis."""
    contours, details, fabric = [], [], []
    for part in parts:
        rings = [[camera.project(v) for v in ring] for ring in part["rings"]]
        boundary = {}
        for face in _faces(rings):
            orient = _area(face[0], face[1], face[-1])
            if abs(orient) < 1e-7 and len(face) > 3:
                orient = _area(face[1], face[2], face[3])
            front = False
            for j in range(1, len(face)-1):
                triangle = face[0], face[j], face[j+1]
                det = _area(*triangle)
                # Malhas fechadas da cena têm a face da frente entre a
                # câmera e as costas. Basta registrar o triângulo mais perto.
                if owner and det <= 0:
                    continue
                occlusion.add(*triangle, owner, det)
                # As duas metades de uma face curva podem ter orientações diferentes.
                if det > 0:
                    front = True
                    for i, a in enumerate(triangle):
                        b = triangle[i-1]
                        if (a, b) in boundary:
                            del boundary[a, b]
                        else:
                            boundary[b, a] = None
            if abs(orient) < 1e-7 or (owner and not front):
                continue
            if clothing:
                fabric.append(face if orient > 0 else face[::-1])
            elif shaded:
                poly = QPolygonF([QPointF(v[0], v[1]) for v in (face if orient > 0 else face[::-1])])
                solid.append((sum(a[2] for a in face) / len(face), _light(face), poly))
        contours.extend(boundary.keys())
        for line in part["lines"]:
            nodes = [camera.project(v) for v in line]
            details.extend(zip(nodes, nodes[1:]))
    return contours, details, fabric


def _fill_bodies(painter, solid):
    if not solid:
        return
    painter.save()
    try:
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setPen(Qt.NoPen)
        palette = [QColor(158 + 3*i, 181 + 2*i, 199 + int(1.6*i)) for i in range(31)]
        for _, luma, poly in sorted(solid, key=lambda item: item[0]):
            painter.setBrush(palette[round(30*luma)])
            painter.drawPolygon(poly)
    finally:
        painter.restore()


def _fabric_path(faces, occlusion, owner, scale):
    """O tom transparente da roupa não deve atravessar outro manequim."""
    tint = QPainterPath()
    tint.setFillRule(Qt.WindingFill)
    ignore = (owner, -owner)
    visible = {}

    def exposed(v):
        if v not in visible:
            visible[v] = not occlusion.hidden(*v, 1.1 * scale, ignore)
        return visible[v]

    def polygon(vertices):
        tint.addPolygon(QPolygonF([QPointF(v[0], v[1]) for v in vertices]))
        tint.closeSubpath()

    def crossing(a, b):
        # Bisseção só nas bordas atravessadas pela outra figura.
        for _ in range(5):
            mid = ((a[0] + b[0]) * .5, (a[1] + b[1]) * .5, (a[2] + b[2]) * .5)
            if exposed(mid):
                a = mid
            else:
                b = mid
        return a

    for face in faces:
        if not owner:
            polygon(face)
            continue
        flags = [exposed(v) for v in face]
        if all(flags):
            polygon(face)
        elif any(flags):
            clipped = []
            for i, v in enumerate(face):
                if flags[i-1] != flags[i]:
                    a, b = (v, face[i-1]) if flags[i] else (face[i-1], v)
                    clipped.append(crossing(a, b))
                if flags[i]:
                    clipped.append(v)
            polygon(clipped)
    return tint


def _outlines(painter, edges, occlusion, owner, clothing, shaded, scale=1.):
    contours, details, fabric = edges
    # Só a própria roupa é transparente para os eixos do corpo, e vice-versa.
    ignore = (-owner,) if owner else ()
    if fabric:
        tint = _fabric_path(fabric, occlusion, owner, scale)
        painter.fillPath(tint, QColor(39, 157, 133, 39 if shaded else 23))
    shadow = QColor("#087868" if clothing else "#4f759b")
    accent = QColor("#209988" if clothing else "#7998b5")
    painter.strokePath(occlusion.path(details, 4 * scale, ignore), QPen(accent, 1.55, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.strokePath(occlusion.path(contours, 1.1 * scale, ignore), QPen(shadow, 2.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def _surface(painter, parts, camera, clothing, shaded):
    if not parts:
        return
    occlusion, solid = Visibility(), []
    edges = _collect(parts, camera, clothing, shaded, occlusion, solid, 0)
    _fill_bodies(painter, solid)
    _outlines(painter, edges, occlusion, 0, clothing, shaded)


def _scene_skeleton(painter, points, camera):
    """Ajusta cabeça e juntas à escala do ator na projeção."""
    from .guides import skeleton

    x, y, z = points["head"]
    hx, hy, _ = camera.project((x, y, z))
    # Das três direções unitárias, duas contribuem para o plano da tela.
    axes = ((x+1, y, z), (x, y+1, z), (x, y, z+1))
    scale = sqrt(sum((u-hx)**2 + (v-hy)**2 for u, v, _ in map(camera.project, axes)) / 2)
    scale = max(.05, min(scale, 10.))
    joints = {}
    for key, pos in points.items():
        u, v, _ = camera.project(pos)
        joints[key] = ((u-hx)/scale, (v-hy)/scale)
    painter.save()
    try:
        painter.translate(hx, hy)
        painter.scale(scale, scale)
        skeleton(painter, joints, dict(camera.transform.proportions).get("head", 100) / 100)
    finally:
        painter.restore()


def draw_scene(painter, models, cameras, shaded=False, wire=False):
    """As câmeras locais projetam na mesma prancha e compartilham profundidades."""
    occlusion, solid = Visibility(cameras[0].camera.orthographic), []
    bodies, clothes, skeletons = [], [], []
    pairs = sorted(zip(models, cameras), key=lambda pair: pair[1].project(pair[0]["points"]["pelvis"])[2])
    for owner, (model, camera) in enumerate(pairs, 1):
        points = model["points"]
        shape = camera.transform.shape
        measures = camera.transform.proportions
        scale = camera.transform.scale * camera.camera.factor
        parts = set(model["parts"])
        if wire or (not shaded and "skeleton" in parts):
            skeletons.append((points, camera))
        if wire:
            continue
        # Índices positivos identificam os corpos e negativos suas roupas.
        if shaded or parts - {"skeleton", "floor", "table"}:
            mesh = body3d.build(points, None if shaded else parts, shape, measures)
            edges = _collect(mesh, camera, False, shaded, occlusion, solid, owner)
            bodies.append((owner, edges, scale))
        if model["top"] or model["bottom"]:
            mesh = clothes3d.build(points, model["top"], model["bottom"], shape, measures)
            edges = _collect(mesh, camera, True, shaded, occlusion, solid, -owner)
            clothes.append((-owner, edges, scale))

    _fill_bodies(painter, solid)
    for owner, edges, scale in bodies:
        _outlines(painter, edges, occlusion, owner, False, shaded, scale)
    for points, camera in skeletons:
        _scene_skeleton(painter, points, camera)
    for owner, edges, scale in clothes:
        _outlines(painter, edges, occlusion, owner, True, shaded, scale)


def draw(painter, settings, camera=None, shaded=False):
    if "scene" in settings:
        from . import scene3d
        if scene3d.needs_scene(settings["scene"]["models"]):
            return scene3d.draw(painter, settings, shaded=shaded)
    from .guides import skeleton
    points = settings["points"]
    parts = set(settings["parts"])
    level = settings.get("floor_level")
    if level is None and ("floor" in parts or settings.get("table") is not None):
        level = floor3d.ground_y(points)
    camera = camera or Camera(points, settings["yaw"], settings["pitch"], settings.get("frame"),
                              settings.get("table"), level)
    if parts.intersection({"floor", "table"}):
        if "floor" in parts:
            floor3d.draw(painter, points, camera, level)
        if "table" in parts:
            floor3d.draw_table(painter, points, camera, settings["table"], level)
    if parts - {"skeleton", "floor", "table"}:
        _surface(painter, body3d.build(points, parts), camera, False, shaded)
    if "skeleton" in parts:
        skeleton(painter, {key: camera.project(v)[:2] for key, v in points.items()})
    if settings["top"] or settings["bottom"]:
        meshes = clothes3d.build(points, settings["top"], settings["bottom"])
        _surface(painter, meshes, camera, True, shaded)
