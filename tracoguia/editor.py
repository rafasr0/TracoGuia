"""Editor modal de pose. Apenas 'Aplicar pose' confirma as alterações na guia."""
from copy import deepcopy
from math import cos, dist, hypot, radians
from time import monotonic

from PyQt5.QtCore import QEvent, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel,
    QPushButton, QShortcut, QScrollArea, QSlider, QSizePolicy, QVBoxLayout, QWidget,
)

from .i18n import tr, variants
from .controls import ToolButton
from . import rig, rig3d, guides, render3d, floor3d, scene3d, measure_ui, proportions
from . import anatomy, collision, grounding, locks, motion
from .library import Library, PoseLibrary
from .shelf import LibraryDialog, PoseDialog
from .camera import Camera
from .quad import QuadViews, paint_cached
from .sections import Section, primary, tabs


def copy_points(points):
    return {name: tuple(xy) for name, xy in points.items()}


def reflected(points):
    out = {}
    for key, (x, y, z) in points.items():
        if key[:2] in ("l_", "r_"):
            key = ("r_" if key.startswith("l_") else "l_") + key[2:]
        out[key] = (rig.WIDTH - x, y, z)
    return out


class Board(QWidget):
    selection = pyqtSignal(str)
    pin_requested = pyqtSignal()
    committed = pyqtSignal(dict)
    orbit = pyqtSignal(int, int)
    moved = pyqtSignal()
    choose_model = pyqtSignal(int)
    begin_position = pyqtSignal()
    positioned = pyqtSignal()
    contact_changed = pyqtSignal()

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.points = copy_points(settings["points"])
        if "yaw" not in settings:
            neutral = rig3d.preset()
            self.points = {key: (*xy, neutral[key][2]) for key, xy in self.points.items()}
        self.yaw, self.pitch = settings.get("yaw", 0), settings.get("pitch", 0)
        self.show_floor = settings.get("show_floor", True)
        self.floor_level = settings.get("floor_level")
        if self.floor_level is None:
            self.floor_level = floor3d.ground_y(self.points)
        self.rotating = None
        self.pin_feet = rig3d.read_feet(settings)
        self.pin_hands = tuple(settings.get("pin_hands", ()))
        self.table, self.show_table = settings.get("table"), settings.get("show_table", True)
        self.active = "chest" if self.pin_hands else "pelvis"
        self.anchor = None
        self._pen_click = None
        self.linked = self.protect = True
        self.realistic = False
        self.limit_ankles = False
        self._foot_axes = {}
        self.contact = self.contact_point = self._path = None
        self.wire = False
        self.handles = True
        self._camera = self._key = None
        self.frame = settings.get("frame")
        scene = deepcopy(settings.get("scene"))
        self.models = (scene["models"] if scene else
                       [scene3d.model(dict(settings, points=self.points, floor_level=self.floor_level))])
        self.index = scene["active"] if scene else 0
        self.view = self.placing = None
        self.group_frame = None
        self.quad = self.panning = None
        self.pane = 0
        self.refine_timer = QTimer(self)
        self.refine_timer.setSingleShot(True)
        self.refine_timer.timeout.connect(self._refine_pane)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.PreventContextMenu)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(230, 320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName(tr("Manequim articulado. Use as setas para mover o ponto selecionado."))
        self.setAccessibleDescription(tr("Clique com o botão direito em um ponto ou pressione F para fixar ou soltar."))

    @property
    def pins(self):
        return tuple(self.models[self.index].get("pins", ()))

    def allows(self, points):
        return all(dist(points[k], self.points[k]) < 1e-7 for k in self.pins)

    def members(self, points=None):
        models = self.models[:]
        m = dict(models[self.index], points=self.points if points is None else points,
                 floor_level=self.floor_level)
        for field in ("pin_hands", "show_table", "table"):
            m.pop(field, None)
        if self.pin_hands:
            m["pin_hands"] = list(self.pin_hands)
        rig3d.write_feet(m, self.pin_feet)
        if self.table is not None:
            m["table"] = self.table
            if not self.show_table:
                m["show_table"] = False
        elif "table" in m["parts"]:
            m["parts"] = [part for part in m["parts"] if part != "table"]
        models[self.index] = m
        return models

    def config(self):
        return scene3d.pack(self.members(), self.index, self.yaw, self.pitch, self.show_floor, self.frame)

    def set_contact(self, hit=None, point=None):
        changed = self.contact != hit
        self.contact, self.contact_point = hit, point
        if changed:
            self.contact_changed.emit()
            self.update()

    def load_members(self, models, index):
        if self.quad and self.members() != models:
            if len(models) != len(self.models):
                self.quad.fit()
            else:
                self.quad.unfreeze()
            if len(models) > 1:
                self.defer_detail()
        self._foot_axes.clear()
        self._path = None
        self.set_contact()
        self.models, self.index = models, index
        m = self.models[index]
        self.points = copy_points(m["points"])
        self.pin_feet = rig3d.read_feet(m)
        self.pin_hands = tuple(m.get("pin_hands", ()))
        self.table, self.show_table = m.get("table"), m.get("show_table", True)
        self.floor_level = m["floor_level"]
        self._key = self._camera = self.view = None
        self.update()

    def change_position(self, **fields):
        if self.quad and self.placing is None:
            self.quad.fit()
            self.defer_detail()
        hit = None
        if (self.linked and self.protect and len(self.models) > 1
                and fields.keys() <= scene3d.LIMITS.keys()):
            fields, hit = collision.Guard(self.members(), self.index).place(fields)
        model = dict(self.models[self.index], **fields)
        for key, (_, _, default) in scene3d.TRAITS.items():
            if model.get(key) == default:
                model.pop(key)
        if not model.get("proportions"):
            model.pop("proportions", None)
        self.models[self.index] = model
        point = collision.Guard(self.members(), self.index).touch(self.points, hit) if hit else None
        self.set_contact(hit, point)
        self.frame = None
        self.positioned.emit()
        self.update()

    def body_at(self, at):
        """Seleciona também entre as alças, inclusive em poses de perfil."""
        if len(self.models) == 1 or not self.handles:
            return None
        pane = self.pane_at(at)
        if pane is None:
            return None
        self.camera(pane)
        viewset = self.quad.view(self, pane) if self.quad else self.view
        k, ox, oy = self.transform(pane)
        pos = ((at.x() - ox) / k, (at.y() - oy) / k)
        bones = [("head", "neck", 40), ("neck", "waist", 52), ("waist", "pelvis", 57),
                 ("l_shoulder", "r_shoulder", 24), ("l_hip", "r_hip", 26)]
        for chain in rig3d._CHAINS:
            bones.extend((a, b, 22) for a, b in zip(chain, chain[1:]))
        hits = []
        cam = viewset.camera
        for i, (m, view) in enumerate(zip(self.members(), viewset.views)):
            dots = {joint: view.project(v) for joint, v in m["points"].items()}
            sizes = m.get("proportions", {})
            for one, two, radius in bones:
                ax, ay, az = dots[one]
                bx, by, bz = dots[two]
                dx, dy = bx - ax, by - ay
                u = max(0, min(1, ((pos[0]-ax)*dx + (pos[1]-ay)*dy) / max(.001, dx*dx + dy*dy)))
                d2 = (pos[0]-ax-u*dx)**2 + (pos[1]-ay-u*dy)**2
                depth = az + u * (bz-az)
                if one in ("head", "neck", "waist"):
                    radius *= sizes.get("chest" if one == "neck" else one, 100) / 100
                elif one.endswith(("shoulder", "elbow", "hip", "knee")):
                    radius *= sizes.get("arm_width" if one.endswith(("shoulder", "elbow")) else "leg_width", 100) / 100
                width = radius * view.transform.scale * cam.scale * cam.factor
                if not cam.orthographic:
                    width *= cam.distance / max(25, cam.distance - depth)
                if d2 < max(7/k, width)**2:
                    hits.append((depth, -d2, i))
        return max(hits)[2] if hits else None

    def sizeHint(self):
        return QSize(500, 690)

    def pane_at(self, at):
        return self.quad.at(self, at) if self.quad else 0

    def defer_detail(self, panes=range(4)):
        # Devolva o controle ao mouse entre vistas de uma cena mais pesada.
        if self.quad and not self.wire:
            self.quad.pending.update(panes)
            self.refine_timer.start(55)

    def _refine_pane(self):
        if not self.quad or not self.quad.pending or not self._idle():
            return
        pending = self.quad.pending
        pane = self.pane if self.pane in pending else min(pending)
        pending.remove(pane)
        self.update(self.quad.rect(self, pane).toAlignedRect())
        if pending:
            self.refine_timer.start(16)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.quad and len(self.models) > 1:
            self.defer_detail()

    def transform(self, pane=0):
        if self.quad:
            return self.quad.transform(self, pane)
        width = scene3d.width(self.models)
        k = min((self.width() - 28) / width, (self.height() - 28) / rig.HEIGHT)
        return k, (self.width() - rig.WIDTH * k) / 2, (self.height() - rig.HEIGHT * k) / 2

    def camera(self, pane=0):
        if self.quad:
            return self.quad.view(self, pane).views[self.index]
        if self.anchor is not None:
            return self.anchor[2]
        if scene3d.needs_scene(self.models):
            models = self.members()
            fixed = self.placing[2] if self.placing else None
            key = (models, self.yaw, self.pitch, self.frame, fixed)
            if key != self._key:
                self.view = scene3d.View(models, self.yaw, self.pitch, self.frame, fixed)
                self._key = key
            return self.view.views[self.index]
        self.view = None
        key = (self.points, self.yaw, self.pitch, self.frame, self.table, self.floor_level)
        if key != self._key:
            self._camera = Camera(*key)
            self._key = key
        return self._camera

    def dot(self, key, camera=None, pane=0):
        k, ox, oy = self.transform(pane)
        x, y, _ = (camera or self.camera(pane)).project(self.points[key])
        return QPointF(ox + x * k, oy + y * k)

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            if self.quad is None:
                self._paint_pane(p, 0, QRectF(self.rect()))
            else:
                for pane in range(4):
                    rect = self.quad.rect(self, pane)
                    if not rect.intersects(QRectF(event.rect())):
                        continue
                    p.save()
                    try:
                        p.setClipRect(rect)
                        self._paint_pane(p, pane, rect)
                        self.quad.caption(p, rect, pane, pane == self.pane)
                    finally:
                        p.restore()
        finally:
            p.end()

    def _paint_pane(self, p, pane, rect):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#fcfbf7"))
        p.drawRoundedRect(rect, 7, 7)
        k, ox, oy = self.transform(pane)
        camera = self.camera(pane)
        if self.quad:
            self.quad.paint(p, self, pane, rect, (k, ox, oy))
        else:
            self._paint_scene(p, camera, k, ox, oy)
        if self.handles:
            self._paint_handles(p, camera, k, ox, oy)

    def _paint_scene(self, p, camera, k, ox, oy):
        p.save()
        p.translate(ox, oy)
        p.scale(k, k)
        p.setPen(QPen(QColor("#edece7"), 1 / k, Qt.DotLine))
        p.drawLine(300, 0, 300, 840)
        p.drawLine(0, 420, 600, 420)
        if self.view is not None and len(self.models) > 1 and self.figure_moving():
            p.restore()
            self.group_frame = paint_cached(p, self, self.view, QRectF(self.rect()),
                                            (k, ox, oy), True, self.group_frame)
            return
        moving = self.figure_moving() or self.rotating is not None
        if self.view is not None:
            self.view.paint(p, self.members(), True, self.wire, self.show_floor, moving=moving)
        else:
            if self.show_floor:
                floor3d.draw(p, self.points, camera, self.floor_level)
            if self.table is not None and self.show_table:
                floor3d.draw_table(p, self.points, camera, self.table, self.floor_level)
            if self.wire:
                guides.skeleton(p, {name: camera.project(xyz)[:2] for name, xyz in self.points.items()})
            elif moving:
                motion.draw(p, self.members(), [camera])
            else:
                config = dict(self.models[self.index], points=self.points, parts=guides.BODY,
                              yaw=self.yaw, pitch=self.pitch)
                render3d.draw(p, config, camera, shaded=True)
        p.restore()

    def _paint_handles(self, p, camera, k, ox, oy):
        if self.contact_point is not None:
            x, y, _ = camera.project(self.contact_point)
            at = QPointF(ox + k*x, oy + k*y)
            limit = isinstance(self.contact, anatomy.Limit)
            radius = 16. if limit else 9.
            p.setPen(QPen(QColor("#23629c" if limit else "#ad431a"), 2))
            p.setBrush(QColor(60, 155, 245, 60) if limit else QColor(255, 170, 50, 100))
            p.drawEllipse(at, radius, radius)
            p.setPen(QPen(QColor("#fff7e2"), 1.5))
            p.drawEllipse(at, radius-2.5, radius-2.5)
        projected = {key: camera.project(xyz) for key, xyz in self.points.items()}
        for key in sorted(projected, key=lambda name: (name == self.active, projected[name][2])):
            x, y, _ = projected[key]
            p.save()
            p.translate(ox + k*x, oy + k*y)
            if self.quad:
                size = max(.64, min(1., k * 1.4))
                p.scale(size, size)
            at = QPointF()
            marked = (key.endswith("_wrist") and key[:2] in self.pin_hands
                      or key.endswith("_ankle") and self.pin_feet == (key[:2],))
            if self.linked and marked:
                p.setPen(QPen(QColor("#17675f"), 1.6))
                p.setBrush(QColor(26, 152, 125, 45))
                p.drawEllipse(at, 10.5, 10.5)
            if key in self.pins:
                p.setPen(QPen(QColor("#59398a"), 3 if key == self.active else 2))
                p.setBrush(QColor("#efe6fc"))
                radius = 12 if key == self.active else 11
                p.drawRoundedRect(QRectF(at.x()-radius, at.y()-radius, 2*radius, 2*radius), 5, 5)
                if key != self.active:
                    p.setBrush(QColor("#69449a"))
                    p.drawEllipse(at, 4, 4)
                    p.restore()
                    continue
            if key == self.active:
                if key not in self.pins:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(205, 91, 39, 45))
                    p.drawEllipse(at, 14, 14)
                p.setBrush(QColor("#b24c22"))
                p.setPen(QPen(QColor("#ffffff"), 2))
                p.drawEllipse(at, 8.5, 8.5)
            else:
                main = key in ("pelvis", "head", "chest", "l_wrist", "r_wrist", "l_ankle", "r_ankle")
                p.setPen(QPen(QColor(23, 103, 95, 255 if main else 175), 2 if main else 1.5))
                p.setBrush(QColor("#f6fffe"))
                radius = 5.3 if main else 3.9
                p.drawEllipse(at, radius, radius)
            p.restore()

    def select(self, key):
        self._path = None
        self.set_contact()
        self.active = key
        self.update()
        self.selection.emit(key)

    def nearest(self, at):
        if not self.handles:
            return None
        # Quando dois pontos coincidem, o seletor de articulação desempata.
        pane = self.pane_at(at)
        if pane is None:
            return None
        camera = self.camera(pane)
        k, ox, oy = self.transform(pane)

        def score(name):
            x, y, depth = camera.project(self.points[name])
            d2 = (at.x()-ox-k*x)**2 + (at.y()-oy-k*y)**2
            # O erro de arredondamento de um pixel não deve desfazer o
            # desempate pelo seletor em uma vista de perfil.
            return (0 if self.quad and d2 < 1 else d2, name != self.active, -depth)

        key = min(self.points, key=score)
        # Deixe espaço para arrastar o corpo entre dois controles próximos.
        radius = (14 if key in self.pins else 10) if self.quad else 17
        return key if score(key)[0] <= radius ** 2 else None

    def press(self, at):
        pane = self.pane_at(at)
        if pane is None:
            return
        self.pane = pane
        key = self.nearest(at)
        self.setFocus()
        if not key:
            index = self.body_at(at)
            if index is not None:
                if index != self.index:
                    self.choose_model.emit(index)
                camera = self.camera(pane)
                if self.quad:
                    self.quad.freeze(self)
                self.placing = (at, self.models[self.index], camera.camera, False)
                self.setCursor(Qt.ClosedHandCursor)
                return
            if pane:
                self.panning = at, self.quad.offset[pane]
            else:
                self.rotating = (at, self.yaw, self.pitch)
            self.setCursor(Qt.SizeAllCursor)
            self.update()
            return
        self.select(key)
        if self.quad:
            self.quad.freeze(self)
        self.anchor = (at, copy_points(self.points), self.camera(pane))
        self.setCursor(Qt.ClosedHandCursor)

    def _toe_limit(self, original, target):
        """Mantenha um arco visível mesmo com a câmera alinhada ao pé."""
        key, camera = self.active, self.camera(self.pane)
        ankle = key[:2] + "ankle"
        ax, ay, _ = camera.project(original[ankle])

        def vector(point):
            x, y, _ = camera.project(point)
            return x-ax, y-ay

        # Levantar e encostar a caneta de novo não deve acumular voltas.
        # A direção de referência só vale para esta perna e esta vista.
        model = self.models[self.index]
        angles = self.quad.angles[self.pane] if self.pane else (self.yaw, self.pitch)
        view = (self.index, self.pane, angles, original[ankle], original[key[:2]+"knee"],
                model["x"], model["y"], model["z"], model["turn"], model.get("scale"))
        if key not in self._foot_axes or self._foot_axes[key][0] != view:
            axis = vector(original[key])
            if hypot(*axis) < 1.e-6:
                axis = vector(target)
            self._foot_axes[key] = view, axis
        ux, uy = self._foot_axes[key][1]
        length = max(hypot(ux, uy), 1.e-6)
        ux, uy = ux / length, uy / length
        lx, ly = vector(self.points[key])
        step = cos(radians(30)) * hypot(lx, ly)
        arc = cos(radians(74))
        margin = min(6., .18 * length)
        if self.anchor:
            # Deslize ao longo do limite em vez de atravessar o centro da
            # articulação, onde deslocamentos mínimos invertem o ângulo.
            x, y, z = camera.project(target)
            sx, sy = vector(original[key])
            advance = min(.32 * length, sx*ux + sy*uy) - (x - ax)*ux - (y - ay)*uy
            if advance > 0.:
                target = camera.unproject(x + advance*ux, y + advance*uy, z)

        def limit(points):
            # Verifique a projeção DEPOIS da rotação 3D e do contato com
            # a grade. Apenas limitar o cursor ainda deixa a ponta saltar.
            x, y = vector(points[key])
            radius = hypot(x, y)
            return max(max(margin, arc * radius) - (x*ux + y*uy),
                       step * radius - (x*lx + y*ly))

        return target, limit

    def solve(self, original, target):
        if self.linked and (self.protect or self.realistic or len(self.pin_feet) == 1):
            guard = collision.Guard(self.members(), self.index, enabled=self.protect,
                                    realistic=self.realistic, limit_ankles=self.limit_ankles)
            # A caneta pode contornar um obstáculo no mesmo gesto. A cinemática
            # conserva a pose inicial como referência para não acumular erro.
            start = (self._path[1] if self._path and self._path[0] is original
                     else original[self.active])
            toe_limit = None
            if self.realistic and self.active.endswith("_foot"):
                target, toe_limit = self._toe_limit(original, target)
            result, reached, hit = guard.move(original, self.active, start, target,
                                              pins=self.pins, pin_feet=self.pin_feet,
                                              pin_hands=self.pin_hands, toe_limit=toe_limit)
            self._path = (original, reached)
            self.set_contact(hit, guard.touch(result, hit) if hit else None)
        else:
            result = locks.move(original, self.active, *target, locked=self.linked,
                                pin_feet=self.pin_feet, pin_hands=self.pin_hands, pins=self.pins)
        hips = self.active in ("pelvis", "l_hip", "r_hip")
        pinned = ((self.pin_feet and hips) or (self.pin_hands and
                  (hips or self.active in ("chest", "waist", "neck", "l_shoulder", "r_shoulder"))))
        if (self.pins or (self.linked and pinned)) and result != original and self.frame is None:
            self.frame = self.camera().framing()
        return result

    def drag(self, at):
        if self.panning is not None:
            start, offset = self.panning
            self.quad.offset[self.pane] = offset + at - start
            self.update()
            return
        if self.placing is not None:
            start, original, cam, started = self.placing
            if not started and (at - start).manhattanLength() < 4:
                return
            if not started:
                self.begin_position.emit()
                self.placing = (start, original, cam, True)
            scale = self.transform(self.pane)[0] * cam.scale * cam.factor
            delta = (at - start) / scale
            if self.pane:
                # Nas vistas ortográficas desloque somente nos dois eixos
                # visíveis. O movimento livre da câmera continua no chão.
                axes = (None, ("x", "y"), ("z", "y"), ("x", "z"))[self.pane]
                values = (delta.x() * (-1 if self.pane == 2 else 1),
                          delta.y() * (-1 if self.pane != 3 else 1))
                fields = {}
                for axis, amount in zip(axes, values):
                    lo, hi = scene3d.LIMITS[axis]
                    fields[axis] = round(max(lo, min(hi, original[axis]+amount)))
                self.change_position(**fields)
                return
            right, forward = delta.x(), delta.y() * (-1 if cam.sb < -.1 else 1)
            x = original["x"] + cam.ca * right + cam.sa * forward
            z = original["z"] - cam.sa * right + cam.ca * forward
            self.change_position(x=round(max(-2000, min(2000, x))), z=round(max(-2000, min(2000, z))))
            return
        if self.rotating:
            start, yaw, pitch = self.rotating
            dx, dy = (at - start).x(), (at - start).y()
            self.orbit.emit(round(yaw - .55 * dx + 180) % 360 - 180, max(-85, min(85, round(pitch + .45 * dy))))
            return
        if self.anchor is None:
            self.setCursor(Qt.OpenHandCursor if self.nearest(at) or self.body_at(at) is not None else Qt.ArrowCursor)
            return
        start, original, camera = self.anchor
        delta = (at - start) / self.transform(self.pane)[0]
        at_start = delta.manhattanLength() < .5
        moving_toe = self.realistic and self.active.endswith("_foot") and self.points != original
        if at_start and not moving_toe:
            self.points = original
            self._path = None
            self.set_contact()
        else:
            x, y, z = camera.project(original[self.active])
            target = original[self.active] if at_start else camera.unproject(x + delta.x(), y + delta.y(), z)
            self.points = self.solve(original, target)
        self.moved.emit()
        self.update()

    def release(self):
        self.group_frame = None
        if self.quad:
            if self.figure_moving():
                self.defer_detail()
            elif self.panning is not None or self.rotating:
                self.defer_detail((self.pane,))
            elif self.quad.pending:
                self.refine_timer.start(16)
        if self.panning is not None:
            self.panning = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
        if self.placing is not None:
            self.placing = None
            self.setCursor(Qt.OpenHandCursor)
            self.update()
        if self.rotating:
            self.rotating = None
            self.setCursor(Qt.ArrowCursor)
            self.update()
        if self.anchor is not None:
            original = self.anchor[1]
            self.anchor = None
            self.setCursor(Qt.OpenHandCursor)
            if self.points != original:
                self.committed.emit(original)
            self.update()

    def _idle(self):
        return self.anchor is self.placing is self.rotating is self.panning is None

    def figure_moving(self):
        return bool((self.anchor and self.anchor[1] != self.points)
                    or (self.placing and self.placing[3]))

    def _pointer_press(self, at, button, buttons):
        if self.quad and button == Qt.MiddleButton and self._idle():
            pane = self.pane_at(at)
            if pane is not None:
                self.pane = pane
                self.panning = at, self.quad.offset[pane]
                self.setFocus()
                self.setCursor(Qt.SizeAllCursor)
                self.update()
        elif button == Qt.RightButton:
            # A trava é um comando isolado. Não inicie nem encerre um
            # arraste da articulação, do manequim ou da câmera.
            if self._idle():
                key = self.nearest(at)
                if key is not None:
                    self.pane = self.pane_at(at)
                    self.select(key)
                    self.pin_requested.emit()
        elif button == Qt.LeftButton and not buttons & Qt.RightButton and self._idle():
            self.press(at)

    def mousePressEvent(self, event):
        event.accept()
        # O driver pode repetir o botão da caneta como mouse sintetizado.
        # Descarte só essa cópia. Dois cliques reais continuam independentes.
        pen, self._pen_click = self._pen_click, None
        if (pen and event.button() == Qt.RightButton and event.source() != Qt.MouseEventNotSynthesized
                and monotonic() - pen[1] < .15
                and (event.localPos() - pen[0]).manhattanLength() <= QApplication.startDragDistance()):
            return
        self._pointer_press(event.localPos(), event.button(), event.buttons())

    def mouseMoveEvent(self, event):
        if not event.buttons() & Qt.RightButton:
            self.drag(event.localPos())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton or (event.button() == Qt.MiddleButton and self.panning):
            self.release()

    def wheelEvent(self, event):
        if not self.quad or not self._idle():
            return super().wheelEvent(event)
        at = event.position()
        pane = self.pane_at(at)
        if pane is not None:
            self.quad.magnify(self, pane, at, event.angleDelta().y() / 120.)
            self.defer_detail((pane,))
            self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event):
        at = event.localPos()
        if self.quad and event.button() == Qt.LeftButton and self._idle() and not self.nearest(at):
            pane = self.pane_at(at)
            if pane is not None and self.body_at(at) is None:
                self.quad.reset(pane)
                self.update()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def tabletEvent(self, event):
        if event.type() == QEvent.TabletPress:
            button = event.button()
            if button == Qt.NoButton:
                button = Qt.RightButton if event.buttons() & Qt.RightButton else Qt.LeftButton
            self._pen_click = (event.posF(), monotonic()) if button == Qt.RightButton else None
            self._pointer_press(event.posF(), button, event.buttons())
        elif event.type() == QEvent.TabletMove and not event.buttons() & Qt.RightButton:
            self.drag(event.posF())
        elif event.type() == QEvent.TabletRelease and event.button() in (Qt.LeftButton, Qt.NoButton):
            self.release()
        event.accept()

    def keyPressEvent(self, event):
        keys = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Down: (0, 1), Qt.Key_Up: (0, -1)}
        if event.key() in keys and self.anchor is None:
            dx, dy = keys[event.key()]
            step = 10 if event.modifiers() & Qt.ShiftModifier else 2
            old = self.points
            cam = self.camera(self.pane)
            x, y, z = cam.project(old[self.active])
            self.points = self.solve(old, cam.unproject(x + dx * step, y + dy * step, z))
            self.moved.emit()
            if old != self.points:
                self.committed.emit(copy_points(old))
                self.update()
            event.accept()
        else:
            super().keyPressEvent(event)


class PoseEditor(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Traço Guia  •  Pose e câmera 3D"))
        self.library = self.pose_library = None
        self.previous, self.future = [], []
        self.board = Board(config)
        main = QVBoxLayout(self)
        main.setContentsMargins(10, 8, 10, 8)
        main.setSpacing(7)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(5)
        main.addLayout(toolbar)
        stage = QHBoxLayout()
        stage.setSpacing(10)
        stage.addWidget(self.board, 1)
        main.addLayout(stage, 1)
        self.sidebar = sidebar = QWidget()
        sidebar.setFixedWidth(max(266, self.fontMetrics().horizontalAdvance(tr("Proporções do manequim")) + 98))
        rail = QVBoxLayout(sidebar)
        rail.setContentsMargins(0, 0, 0, 0)
        rail.setSpacing(6)
        self.pages = tabs(tr("Ferramentas do editor 3D"))

        def page(title):
            area = QScrollArea()
            area.setFrameShape(QScrollArea.NoFrame)
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            contents = QWidget()
            layout = QVBoxLayout(contents)
            layout.setSpacing(6)
            layout.setContentsMargins(1, 5, 1, 2)
            area.setWidget(contents)
            self.pages.addTab(area, title)
            return layout

        side, body, scene = page("Pose"), page(tr("Corpo")), page(tr("Cena"))

        def label(text, bold=False):
            item = QLabel(text)
            item.setWordWrap(True)
            f = item.font()
            f.setBold(bold)
            item.setFont(f)
            return item

        def action(name, fn):
            b = QPushButton(name)
            b.setMinimumHeight(30)
            b.setAutoDefault(False)
            b.clicked.connect(lambda checked=False: fn())
            return b

        def menu(name):
            options = QComboBox()
            options.setAccessibleName(name)
            options.setMinimumHeight(30)
            options.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            return options

        def control(layout, limit, labeltext, align=None):
            bar = QSlider(Qt.Horizontal)
            bar.setRange(-limit, limit)
            bar.setAccessibleName(labeltext)
            line = QHBoxLayout()
            caption = QLabel(labeltext)
            if align:
                caption.setMinimumWidth(caption.fontMetrics().horizontalAdvance(align))
            line.addWidget(caption)
            line.addWidget(bar, 1)
            value = QLabel()
            value.setMinimumWidth(max(39, value.fontMetrics().horizontalAdvance("200%")))
            line.addWidget(value)
            layout.addLayout(line)
            return bar, value

        choose = QHBoxLayout()
        self.model_box = menu(tr("Manequim ativo"))
        self.model_box.activated[int].connect(self.switch_model)
        self.board.choose_model.connect(self.switch_model)
        choose.addWidget(self.model_box, 1)
        self.library_btn = action(tr("Meus manequins…"), self.open_library)
        self.library_btn.setToolTip(tr("Salve este personagem ou traga um manequim de outro desenho."))
        body.addWidget(self.library_btn)
        self.add_btn = action(tr("+ Adicionar"), self.add_model)
        self.add_btn.setToolTip(tr("Adicionar um manequim à mesma cena 3D."))
        choose.addWidget(self.add_btn)
        self.presets = menu(tr("Pose inicial"))
        self.presets.addItem(tr("Pose inicial…"))
        self.presets.addItems([tr(name) for name in rig.PRESETS])
        self.presets.addItem(tr("De joelhos"), "kneel")
        self.presets.addItem(tr("Quatro apoios"), "fours")
        self.presets.insertSeparator(self.presets.count())
        self.presets.addItem(tr("Minhas poses…"), "gallery")
        self.presets.activated[int].connect(self.load_pose)
        self.presets.setMaximumWidth(max(152, self.fontMetrics().horizontalAdvance(tr("Quatro apoios")) + 48))
        toolbar.addWidget(self.presets, 1)
        self.poses_btn = action(tr("Minhas poses…"), self.open_poses)
        self.poses_btn.setToolTip(tr("Salve um gesto ou use em outro personagem sem mudar as medidas."))
        side.addWidget(self.poses_btn)
        self.views = menu(tr("Vista da câmera"))
        self.views.addItems([tr("Escolher vista…"), tr("Frente"), tr("Três quartos"), tr("Perfil"), tr("Costas"), tr("De cima"), tr("De baixo")])
        self.views.activated[int].connect(self.view_preset)
        self.mode = menu(tr("Movimento"))
        self.mode.addItems([tr("Articulado"), tr("Livre (deformar)"), tr("Realista")])
        self.mode.setToolTip(tr("Realista limita as dobras. Articulado conserva os comprimentos. Livre permite esticar."))
        self.mode.currentIndexChanged.connect(self.mode_changed)
        for box in (self.mode, self.views):
            longest = max(self.fontMetrics().horizontalAdvance(box.itemText(i)) for i in range(box.count()))
            box.setMaximumWidth(max(128, longest + 42))
            toolbar.addWidget(box, 1)
        toolbar.addStretch()
        self.pin_point = ToolButton("unlock", tr("Fixar ponto"), toggle=True)
        self.pin_point.setToolTip(tr("Clique com o botão direito no ponto ou pressione F para fixar ou soltar."))
        self.pin_point.clicked.connect(self.toggle_point)
        self.board.pin_requested.connect(self.pin_point.click)
        QShortcut(QKeySequence("F"), self.board, activated=self.pin_point.click,
                  context=Qt.WidgetShortcut)
        self.joint = menu(tr("Ponto selecionado"))
        for key, name in rig.LABELS.items():
            self.joint.addItem(tr(name), key)
        self.joint.setCurrentIndex(self.joint.findData(self.board.active))
        self.joint.activated[int].connect(self.choose)
        self.board.selection.connect(lambda key: self.joint.setCurrentIndex(self.joint.findData(key)))
        joint_width = max(self.fontMetrics().horizontalAdvance(tr(name)) for name in rig.LABELS.values())
        self.joint.setFixedWidth(max(144, joint_width + 42))
        self.help = label("")
        self.help.setTextFormat(Qt.PlainText)
        self.help.setMinimumHeight(self.fontMetrics().lineSpacing() * 2 + 6)
        self.help.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

        group, body_group, scene_group = [], [], []
        self.positions, self.position_start = {}, None

        def slider(section, field, title, limits):
            align = tr("Musculatura") if section is self.physique else tr("Girar corpo")
            bar, number = control(section.box, limits[1], title, align)
            bar.setMinimum(limits[0])
            bar.sliderPressed.connect(self.start_position)
            bar.valueChanged.connect(lambda value, key=field: self.move_position(key, value))
            bar.sliderReleased.connect(self.finish_position)
            self.positions[field] = bar, number
        self.physique = Section(body, tr("Tipo de corpo"), body_group)
        self.base_box = menu(tr("Base do corpo"))
        self.base_box.addItems([tr("Base neutra"), tr("Base masculina"), tr("Base feminina")])
        self.base_box.currentIndexChanged.connect(lambda value: self.move_position("base", value))
        self.physique.box.addWidget(self.base_box)
        for field, title in (("scale", tr("Altura")), ("fat", tr("Gordura")), ("muscle", tr("Musculatura"))):
            slider(self.physique, field, title, scene3d.TRAITS[field])
        self.positions["scale"][0].setToolTip(tr("Tamanho proporcional, de 25% a 200%. O apoio fica na mesma altura."))
        self.positions["fat"][0].setToolTip(tr("À esquerda, mais magro. À direita, mais volume no abdômen e nos membros."))
        self.positions["muscle"][0].setToolTip(tr("À direita, aumente a musculatura do tronco, braços e pernas."))
        self.reset_body = action(tr("Restaurar corpo"), self.reset_physique)
        self.reset_body.setToolTip(tr("Voltar à base neutra e à altura de 100%, mantendo a pose e a posição."))
        self.physique.box.addWidget(self.reset_body)
        measure_ui.build(self, body, body_group, menu, action)
        self.measure_section.toggled.connect(self.update_tip)
        self.arrange = Section(scene, tr("Posição na cena"), scene_group)
        for field, title in (("x", tr("Lado")), ("z", tr("Distância")), ("y", tr("Elevação")), ("turn", tr("Girar corpo"))):
            slider(self.arrange, field, title, scene3d.LIMITS[field])
        self.positions["z"][0].setToolTip(tr("Valores positivos trazem o corpo para a frente da cena."))
        self.positions["y"][0].setToolTip(tr("Zero mantém os pés na altura do chão."))
        self.board.positioned.connect(self.sync_position)
        self.board.begin_position.connect(lambda: self.record(self.board.points))
        manage = QHBoxLayout()
        self.duplicate_btn = action(tr("Duplicar"), lambda: self.add_model(True))
        self.remove_btn = action(tr("Remover"), self.remove_model)
        manage.addWidget(self.duplicate_btn)
        manage.addWidget(self.remove_btn)
        self.arrange.box.addLayout(manage)
        self.supports = Section(side, tr("Apoios"), group)
        supports = self.supports.box

        def support_row(feet):
            row = QHBoxLayout()
            title = QLabel(tr("Fixar pés") if feet else tr("Fixar mãos"))
            title.setMinimumWidth(title.fontMetrics().horizontalAdvance(tr("Fixar mãos")) + 4)
            row.addWidget(title, 1)
            checks = {}
            for prefix, label, suffix in (("l_", tr("Esq."), "esquerd"), ("r_", tr("Dir."), "direit")):
                check = QCheckBox(label)
                part = "pé " + suffix + "o" if feet else "mão " + suffix + "a"
                check.setAccessibleName(tr("Fixar " + part))
                check.setToolTip(tr("Mantém o " + part + " no lugar ao mover a bacia." if feet else
                                  "Mantém a " + part + " no lugar ao mover o tronco."))
                check.setMinimumHeight(28)
                check.setStyleSheet("""
                    QCheckBox { padding: 2px 6px; border: 1px solid rgba(120,130,134,65);
                                border-radius: 4px; }
                    QCheckBox:checked { background: rgba(48,150,133,38); border-color: #399586; }
                    QCheckBox:hover, QCheckBox:focus { border-color: palette(highlight); }
                """)
                check.toggled.connect(self.support_changed)
                checks[prefix] = check
                row.addWidget(check)
            supports.addLayout(row)
            return checks

        self.foot_checks = support_row(True)
        self.ground_btn = action(tr("Pés no chão"), self.ground)
        supports.addWidget(self.ground_btn)
        self.hand_checks = support_row(False)
        hands = QHBoxLayout()
        self.palms_btn = action(tr("Mãos no chão"), self.ground_hands)
        self.palms_btn.setToolTip(tr("Use de joelhos ou com o tronco baixo. Apoia as mãos marcadas ou as duas."))
        hands.addWidget(self.palms_btn)
        self.table_btn = action(tr("Apoiar na mesa"), self.place_hands)
        self.table_btn.setToolTip(tr("Apoia as mãos marcadas. Se nenhuma estiver marcada, usa as duas."))
        hands.addWidget(self.table_btn)
        supports.addLayout(hands)
        # Em telas baixas a barra vertical precisa caber junto dos dois botões.
        scrollbar = self.pages.widget(0).verticalScrollBar().sizeHint().width()
        pair_width = self.palms_btn.sizeHint().width() + self.table_btn.sizeHint().width()
        sidebar.setFixedWidth(max(sidebar.width(), pair_width + scrollbar + 24))
        self.table_visible = QCheckBox(tr("Mostrar mesa"))
        self.table_visible.setToolTip(tr("Em Guias, escolha Partes escolhidas → Traços-guia → Mesa de apoio."))
        self.table_visible.toggled.connect(self.toggle_table)
        supports.addWidget(self.table_visible)
        self.clear_pins = action(tr("Soltar pontos fixos"), lambda: self.set_pins(()))
        supports.addWidget(self.clear_pins)

        self.adjust = Section(side, tr("Ajustes da pose"), group)
        fine = self.adjust.box
        self.collision_check = QCheckBox(tr("Evitar colisões"))
        self.collision_check.setChecked(True)
        self.collision_check.setToolTip(
            tr("Limita o movimento ao tocar outra parte do corpo ou outro manequim. "
            "Desmarque para permitir sobreposições."))
        self.collision_check.toggled.connect(self.collision_changed)
        fine.addWidget(self.collision_check)
        self.ankle_check = QCheckBox(tr("Limitar tornozelos"))
        self.ankle_check.setToolTip(
            tr("Limita o ângulo do tornozelo ao mover a perna ou a bacia. "
            "O giro da ponta do pé continua limitado mesmo com a opção desligada."))
        self.ankle_check.toggled.connect(self.ankle_changed)
        fine.addWidget(self.ankle_check)
        self.z, self.z_label = control(fine, 500, tr("Profundidade"))
        self.z.setToolTip(tr("Valores positivos levam o ponto para a frente do corpo."))
        self.depth_start = None
        self.z.sliderPressed.connect(self.depth_press)
        self.z.valueChanged.connect(self.depth_move)
        self.z.sliderReleased.connect(self.depth_release)
        self.flip = action(tr("Inverter dobra"), self.invert)
        self.flip.setToolTip(tr("Troca o lado do cotovelo ou joelho sem mover o pulso ou o tornozelo."))
        fine.addWidget(self.flip)
        fine.addWidget(action(tr("Espelhar pose"), self.mirror_pose))
        self.repair = action(tr("Reparar pose"), self.restore)
        self.repair.setToolTip(tr("Reconecta os membros usando suas proporções. Use Desfazer para voltar."))
        fine.addWidget(self.repair)

        self.visual = Section(scene, tr("Câmera e exibição"), scene_group)
        view = self.visual.box
        self.yaw, self.yaw_label = control(view, 180, tr("Giro"))
        self.pitch, self.pitch_label = control(view, 85, tr("Altura"))
        self.yaw.valueChanged.connect(self.camera_changed)
        self.pitch.valueChanged.connect(self.camera_changed)
        self.board.orbit.connect(self.set_camera)
        self.set_camera(self.board.yaw, self.board.pitch)
        self.board.frame = config.get("frame")
        self.floor = QCheckBox(tr("Mostrar chão"))
        self.floor.setChecked(self.board.show_floor)
        self.floor.setToolTip(tr("Em Guias, escolha Partes escolhidas → Traços-guia → Chão em perspectiva."))
        self.floor.toggled.connect(self.toggle_floor)
        view.addWidget(self.floor)
        self.wire = QCheckBox(tr("Ver só a estrutura"))
        self.wire.toggled.connect(self.simplify)
        view.addWidget(self.wire)
        self.handles = QCheckBox(tr("Mostrar pontos"))
        self.handles.setChecked(True)
        self.handles.toggled.connect(self.toggle_handles)
        view.addWidget(self.handles)
        self.board.selection.connect(self.point_status)
        self.board.selection.connect(self.update_tip)
        self.board.moved.connect(self.point_status)
        self.board.contact_changed.connect(self.update_tip)
        for layout in (side, body, scene):
            layout.addStretch()
        self.undo_btn = ToolButton("undo", tr("Desfazer") + "  Ctrl+Z", self.undo)
        self.redo_btn = ToolButton("redo", tr("Refazer") + "  Ctrl+Shift+Z", self.redo)
        toolbar.addWidget(self.undo_btn)
        toolbar.addWidget(self.redo_btn)
        self.board.committed.connect(self.record)
        self.history_buttons()
        for key, fn in (("Ctrl+Z", self.undo), ("Ctrl+Shift+Z", self.redo), ("Ctrl+Y", self.redo)):
            QShortcut(QKeySequence(key), self, activated=fn)
        self.apply_btn = action(tr("Aplicar pose"), self.accept)
        self.apply_btn.setDefault(True)
        primary(self.apply_btn)
        self.fullscreen_btn = ToolButton("expand", tr("Tela cheia   F11"), self.toggle_fullscreen)
        self.window_geometry = None
        self.quad_btn = ToolButton("quad", tr("Quatro vistas") + "  Q", toggle=True)
        self.quad_btn.setToolTip(tr("Quatro vistas (Q). Arraste em qualquer vista. Use a roda para aproximar e o botão do meio para deslocar."))
        self.quad_btn.toggled.connect(self.toggle_quad)
        QShortcut(QKeySequence("Q"), self.board, activated=self.quad_btn.click, context=Qt.WidgetShortcut)
        toolbar.addWidget(self.quad_btn)
        toolbar.addWidget(self.fullscreen_btn)
        self.tools = ToolButton("tools", tr("Ferramentas"), show_text=True, toggle=True)
        self.tools.setToolTip(tr("Mostrar ou ocultar Pose, Corpo e Cena."))
        toolbar.addWidget(self.tools)
        rail.addLayout(choose)
        rail.addWidget(self.pages, 1)
        stage.addWidget(sidebar)
        sidebar.hide()
        self.tools.toggled.connect(self.show_tools)
        # A seleção continua acessível com a lateral recolhida.
        confirm = QHBoxLayout()
        confirm.setSpacing(5)
        confirm.addWidget(self.joint, 1)
        confirm.addWidget(self.pin_point)
        confirm.addSpacing(5)
        self.help.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        confirm.addWidget(self.help, 3)
        confirm.addWidget(action(tr("Cancelar"), self.reject))
        confirm.addWidget(self.apply_btn)
        main.addLayout(confirm)
        screen = parent.screen() if parent else QApplication.primaryScreen()
        size = screen.availableGeometry().size()
        self.pages.currentChanged.connect(self.update_tip)
        self.supports.setChecked(True)
        self.physique.setChecked(True)
        self.arrange.setChecked(True)
        self.mode_changed(0)
        self.sync_models()
        preferred = 1180 if scene3d.width(self.board.models) == scene3d.WIDTH else 825
        self.resize(min(preferred, int(size.width() * .85)), min(850, int(size.height() * .88)))
        self.board.setFocus()

    def toggle_quad(self, enabled):
        self.finish_gesture()
        self.board.refine_timer.stop()
        self.board.quad = QuadViews() if enabled else None
        self.board.pane = 0
        if enabled and len(self.board.models) > 1:
            self.board.defer_detail()
        self.board.update()
        self.board.setFocus()
        if enabled:
            self.help.setText(tr("Roda para zoom. Arraste com o botão do meio. Duplo clique no fundo para reenquadrar."))
        else:
            self.update_tip()

    def show_tools(self, visible):
        self.finish_gesture()
        self.sidebar.setVisible(visible)
        self.update_tip()
        self.board.setFocus()

    def finish_gesture(self):
        self.board.release()
        if self.depth_start is not None:
            self.depth_release()
        self.finish_position()

    def sync_models(self):
        b = self.board
        multi = len(b.models) > 1
        self.apply_btn.setText(tr("Aplicar cena") if multi else tr("Aplicar pose"))
        self.model_box.clear()
        for i, m in enumerate(b.models):
            self.model_box.addItem(m["name"], i)
        self.model_box.setCurrentIndex(b.index)
        self.remove_btn.setEnabled(len(b.models) > 1)
        self.arrange.summary(tr("%d na cena") % len(b.models) if len(b.models) > 1 else "")
        self.views.setToolTip(tr("Arraste o corpo para mover ou o fundo para girar.")
                              if multi else tr("Arraste o fundo para girar a câmera."))
        self.sync_position()
        self.sync_supports()
        self.point_status()
        self.board.update()

    def switch_model(self, index):
        self.finish_gesture()
        b = self.board
        if 0 <= index < len(b.models) and index != b.index:
            b.load_members(b.members(), index)
            self.sync_models()
            b.setFocus()

    def open_library(self):
        self.finish_gesture()
        try:
            if self.library is None:
                self.library = Library()
            dialog = LibraryDialog(self, self.library)
        except (OSError, ValueError) as exc:
            self.help.setText(str(exc))
            return
        try:
            if dialog.exec_() == QDialog.Accepted and dialog.selection is not None:
                self.load_character(dialog.selection, dialog.substitute)
        finally:
            dialog.deleteLater()

    def open_poses(self):
        self.finish_gesture()
        try:
            if self.pose_library is None:
                self.pose_library = PoseLibrary()
            dialog = PoseDialog(self, self.pose_library)
        except (OSError, ValueError) as exc:
            self.help.setText(str(exc))
            return
        try:
            if dialog.exec_() == QDialog.Accepted and dialog.selection is not None:
                self.replace(*dialog.selection)
        finally:
            dialog.deleteLater()

    def load_character(self, character, substitute):
        b = self.board
        models = b.members()
        current = models[b.index]
        if substitute and b.pins:
            self.pin_warning()
            return
        fresh = deepcopy(character)
        names = {m["name"] for i, m in enumerate(models) if not substitute or i != b.index}
        number = 2
        while fresh["name"] in names:
            fresh["name"] = "%s (%d)" % (character["name"], number)
            number += 1
        # A visualização de partes é uma escolha do desenho, não do personagem.
        fresh["parts"] = guides.BODY.copy()
        if "floor" in current["parts"]:
            fresh["parts"].append("floor")
        self.record(b.points)
        if substitute:
            for key in scene3d.LIMITS:
                fresh[key] = current[key]
            models[b.index] = fresh
            index = b.index
        else:
            fresh["x"], fresh["z"] = scene3d.place_new(models, b.yaw, fresh.get("scale", 100))
            index = len(models)
            models.append(fresh)
        b.load_members(models, index)
        b.frame = None
        b.select("pelvis")
        self.sync_models()
        b.setFocus()

    def add_model(self, duplicate=False):
        self.finish_gesture()
        b = self.board
        self.record(b.points)
        models = b.members()
        source = models[b.index]
        fresh = deepcopy(source) if duplicate else scene3d.model(guides.default())
        if not duplicate and "floor" in source["parts"]:
            fresh["parts"].append("floor")
        names = {m["name"] for m in models}
        number = 1
        while any(pattern % number in names for pattern in variants("Manequim %d")):
            number += 1
        fresh["name"] = tr("Manequim %d") % number
        fresh["x"], fresh["z"] = scene3d.place_new(models, b.yaw, fresh.get("scale", 100))
        models.append(fresh)
        b.load_members(models, len(models)-1)
        b.frame = None
        b.select("pelvis")
        self.sync_models()
        b.setFocus()

    def remove_model(self):
        self.finish_gesture()
        b = self.board
        if len(b.models) <= 1:
            return
        self.record(b.points)
        models = b.members()
        models.pop(b.index)
        b.load_members(models, min(b.index, len(models)-1))
        b.frame = None
        self.sync_models()
        b.setFocus()

    def sync_position(self):
        m = self.board.models[self.board.index]
        measure_ui.sync(self, m.get("proportions", {}))
        self.base_box.blockSignals(True)
        self.base_box.setCurrentIndex(m.get("base", 0))
        self.base_box.blockSignals(False)
        for key, (bar, label) in self.positions.items():
            value = round(m.get(key, 100 if key == "scale" else 0))
            bar.blockSignals(True)
            bar.setValue(value)
            bar.blockSignals(False)
            suffix = {"scale": "%", "turn": "°"}.get(key, "")
            label.setText(("%+d" % value if value and key in ("fat", "muscle") else str(value)) + suffix)
        base = tr(("Neutra", "Masculina", "Feminina")[self.base_box.currentIndex()])
        self.physique.summary("%s · %d%%" % (base, m.get("scale", 100)))
        self.reset_body.setEnabled(any(m.get(k, d) != d for k, (_, _, d) in scene3d.TRAITS.items()))

    def change_measure(self, key, value):
        # Todo o arraste usa os ossos e apoios do primeiro evento, evitando deriva.
        b = self.board
        origin = self.position_start or self.snapshot(b.points)
        models, index = origin[:2]
        source = models[index]
        old = source.get("proportions", {})
        target = dict(old)
        keys = (key,)
        for pair in measure_ui.PAIRS:
            if key in pair and self.measure_links[pair[0]].isChecked():
                keys = pair
                break
        for name in keys:
            target[name] = value
        self._measure_apply(origin, target)

    def reset_proportions(self):
        self.finish_gesture()
        self._measure_apply(self.snapshot(self.board.points), {}, reset=True)

    def _measure_apply(self, origin, target, reset=False):
        b = self.board
        source = origin[0][origin[1]]
        previous = source.get("proportions", {})
        desired = {k: v for k, v in target.items() if v != 100}

        def attempt(values):
            candidate = proportions.resize(source["points"], previous, values,
                                           pin_feet=b.pin_feet if b.linked else (),
                                           pin_hands=b.pin_hands if b.linked else ())
            return candidate if candidate is not None and b.allows(candidate) else None

        points = attempt(desired)
        limited = points is None
        if limited and not reset:
            # Busca o maior passo inteiro possível sem soltar um apoio.
            keys = set(previous) | set(desired)
            delta = {k: desired.get(k, 100) - previous.get(k, 100) for k in keys}
            steps = max(map(abs, delta.values()), default=0)
            lo, hi = 0, steps
            desired, points = dict(previous), source["points"]
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                trial = {k: previous.get(k, 100) + round(d * mid / steps) for k, d in delta.items()}
                trial = {k: v for k, v in trial.items() if v != 100}
                result = attempt(trial)
                if result is None:
                    hi = mid
                else:
                    lo, desired, points = mid, trial, result
        current = b.models[b.index].get("proportions", {})
        if points is not None and current != desired:
            if self.position_start is None:
                self.push_history(origin)
            b.points = copy_points(points)
            b.change_position(proportions=desired)
            self.point_status()
        else:
            measure_ui.sync(self, current)
        if limited and b.pins:
            self.pin_warning()
        elif limited:
            self.help.setText(tr("Limite da pose. Solte os apoios ou mude a pose para ajustar essa medida."))
        else:
            self.update_tip()

    def reset_physique(self):
        self.finish_gesture()
        self.record(self.board.points)
        self.board.change_position(**{k: d for k, (_, _, d) in scene3d.TRAITS.items()})

    def start_position(self):
        self.position_start = self.snapshot(self.board.points)

    def move_position(self, key, value):
        if self.position_start is None:
            self.record(self.board.points)
        self.board.change_position(**{key: value})

    def finish_position(self):
        if self.position_start is not None:
            if self.position_start != self.snapshot(self.board.points):
                self.push_history(self.position_start)
            self.position_start = None

    def toggle_fullscreen(self):
        self.finish_gesture()
        if self.isFullScreen():
            self.showNormal()
            if self.window_geometry is not None:
                self.restoreGeometry(self.window_geometry)
        else:
            self.window_geometry = self.saveGeometry()
            self.showFullScreen()
        self.board.setFocus()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.WindowStateChange and hasattr(self, "fullscreen_btn"):
            self.fullscreen_btn.caption(tr("Sair da tela cheia    F11") if self.isFullScreen() else tr("Tela cheia    F11"))
            self.fullscreen_btn.set_glyph("collapse" if self.isFullScreen() else "expand")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_F11 or (event.key() == Qt.Key_Escape and self.isFullScreen()):
            if not event.isAutoRepeat():
                self.toggle_fullscreen()
            event.accept()
            return
        super().keyPressEvent(event)

    def view_preset(self, i):
        if i:
            angles = [(0, 0), (40, 8), (90, 0), (180, 0), (12, 55), (12, -50)]
            self.set_camera(*angles[i - 1])
            self.views.setCurrentIndex(0)

    def set_camera(self, yaw, pitch):
        self.yaw.setValue(yaw)
        self.pitch.setValue(pitch)
        self.camera_changed()

    def camera_changed(self):
        angles = self.yaw.value(), self.pitch.value()
        changed = (self.board.yaw, self.board.pitch) != angles
        self.board.yaw, self.board.pitch = angles
        if changed:
            if self.board.quad:
                self.board.quad.fixed[0] = None
            self.board.frame = None
            self.center_supports()
        self.yaw_label.setText("%d°" % self.board.yaw)
        self.pitch_label.setText("%d°" % self.board.pitch)
        self.board.update()

    def center_supports(self):
        """Dê espaço à caneta abaixo das palmas sem deslocar uma cena em grupo."""
        b = self.board
        if (len(b.models) != 1 or len(b.pin_hands) != 2 or b.table is not None
                or any(abs(b.points[s+"wrist"][1] + 8. - b.floor_level) > .1 for s in b.pin_hands)):
            return
        cam = b.camera()
        scale, ox, oy = cam.framing()
        heights = [cam.project(pt)[1] for pt in b.points.values()]
        # Os pontos das extremidades ficam dentro da silhueta. Reserve
        # um pouco mais de altura para o volume acima do ombro e da bacia.
        center = (min(heights) + max(heights)) / 2. - 17.
        b.frame = [scale, ox, oy + (center - rig.HEIGHT / 2.) / scale]

    def toggle_point(self, checked):
        b = self.board
        pins = set(b.pins)
        if checked:
            pins.add(b.active)
        else:
            pins.discard(b.active)
        self.set_pins([k for k in rig.LABELS if k in pins])

    def set_pins(self, pins):
        self.finish_gesture()
        b = self.board
        if tuple(pins) != b.pins:
            self.record(b.points)
            model = dict(b.models[b.index])
            if pins:
                model["pins"] = list(pins)
            else:
                model.pop("pins", None)
            b.models[b.index] = model
            self.point_status()
            self.update_tip()
            b.update()
            b.setFocus()

    def pin_warning(self):
        self.help.setText(tr("Um ponto fixo impede a mudança. Clique com o botão direito no quadrado roxo para soltá-lo."))

    def point_status(self):
        key = self.board.active
        locked = key in self.board.pins
        if locked != self.pin_point.isChecked():
            self.pin_point.setChecked(locked)
        self.pin_point.set_glyph("lock" if locked else "unlock")
        self.pin_point.caption((tr("Soltar ponto") if locked else tr("Fixar ponto")) + "  F")
        self.pin_point.setToolTip(tr("Clique com o botão direito no ponto ou pressione F para fixar ou soltar."))
        self.clear_pins.setVisible(bool(self.board.pins))
        self.clear_pins.setText(tr("Soltar pontos fixos (%d)") % len(self.board.pins))
        z = round(self.board.points[key][2])
        if self.depth_start is None:
            self.z.blockSignals(True)
            self.z.setValue(z)
            self.z.blockSignals(False)
        self.z_label.setText(str(z))
        visible = key.startswith(("l_", "r_"))
        if self.board.realistic and visible:
            joint = rig3d._MEMBERS[key][1]
            visible = anatomy.Limit(joint, "sentido da dobra") in anatomy.excess(self.board.points)
        self.flip.setVisible(visible)

    def depth_press(self):
        self.depth_start = copy_points(self.board.points)

    def depth_move(self, value):
        key = self.board.active
        old = self.depth_start or self.board.points
        x, y, z = old[key]
        new = self.board.solve(old, (x, y, value))
        if self.depth_start is None and old != new:
            self.record(old)
        self.board.points = new
        self.point_status()
        self.board.update()

    def depth_release(self):
        if self.depth_start and self.depth_start != self.board.points:
            self.record(self.depth_start)
        self.depth_start = None
        self.point_status()

    def invert(self):
        b = self.board
        new = rig3d.flip(b.points, b.active)
        if b.realistic:
            before = anatomy.excess(b.points, limit_ankles=b.limit_ankles)
            now = anatomy.excess(new, limit_ankles=b.limit_ankles)
            if not before or any(d > before.get(k, 0.) + 1e-7 for k, d in now.items()):
                self.help.setText(tr("O modo Realista mantém o sentido natural da dobra."))
                return
            if b.protect:
                guard = collision.Guard(b.members(), b.index)
                old = guard.contacts(b.points)
                if any(d > old.get(k, 0.) + 1e-7 for k, d in guard.contacts(new).items()):
                    self.help.setText(tr("A correção encostaria no corpo. Ajuste a profundidade."))
                    return
        if new != b.points:
            self.replace(new)

    def collision_changed(self, enabled):
        self.board.protect = enabled
        self.board._path = None
        self.board.set_contact()
        self.update_tip()

    def ankle_changed(self, enabled):
        self.board.limit_ankles = enabled
        self.board._path = None
        self.board.set_contact()
        self.update_tip()

    def mode_changed(self, index):
        self.board._foot_axes.clear()
        self.board.linked = index != 1
        self.board.realistic = index == 2
        self.ankle_check.setVisible(self.board.realistic)
        self.flip.setText(tr("Corrigir dobra") if self.board.realistic else tr("Inverter dobra"))
        self.point_status()
        self.collision_check.setEnabled(self.board.linked)
        self.collision_changed(self.collision_check.isChecked())
        self.table_btn.setEnabled(self.board.linked)
        self.palms_btn.setEnabled(self.board.linked)
        for check in (*self.foot_checks.values(), *self.hand_checks.values()):
            check.setEnabled(self.board.linked)
        self.support_summary()

    def support_changed(self):
        self.finish_gesture()
        b = self.board
        self.record(b.points)
        b.pin_feet = tuple(s for s, check in self.foot_checks.items() if check.isChecked())
        b.pin_hands = tuple(s for s, check in self.hand_checks.items() if check.isChecked())
        b.set_contact()
        self.support_summary()
        b.update()

    def toggle_table(self, show):
        self.board.show_table = show
        self.board.update()

    def sync_supports(self):
        for controls, sides in ((self.foot_checks, self.board.pin_feet),
                                (self.hand_checks, self.board.pin_hands)):
            for side, check in controls.items():
                check.blockSignals(True)
                check.setChecked(side in sides)
                check.blockSignals(False)
        self.table_visible.setVisible(self.board.table is not None)
        self.table_visible.blockSignals(True)
        self.table_visible.setChecked(self.board.table is not None and self.board.show_table)
        self.table_visible.blockSignals(False)
        self.support_summary()

    def ground_hands(self):
        self.finish_gesture()
        b = self.board
        sides = b.pin_hands or ("l_", "r_")
        guard = collision.Guard(b.members(), b.index, enabled=b.protect)
        t = guard.transform
        q = grounding.palms(b.points, t.local_floor, sides, t.shape, t.proportions)
        if q is None:
            self.help.setText(tr("O chão ficou fora de alcance. Baixe o tronco ou escolha a pose De joelhos."))
            return
        if b.realistic:
            def limits(p):
                return anatomy.excess(p, t.local_floor, guard.foot_size, b.pin_feet, limit_ankles=b.limit_ankles)
            hit = collision._worse(limits(b.points), limits(q))
            if hit:
                self.help.setText(anatomy.hint(hit))
                return
        if collision._worse(guard.contacts(b.points), guard.contacts(q)):
            self.help.setText(tr("O apoio causaria uma colisão. Afaste as figuras ou ajuste os braços."))
            return
        if not self.replace(q):
            return
        b.pin_hands, b.table = sides, None
        self.floor.setChecked(True)
        self.sync_supports()
        self.center_supports()
        b.select("chest")

    def place_hands(self):
        sides = self.board.pin_hands or ("l_", "r_")
        result = rig3d.on_table(self.board.points, sides)
        if not result:
            self.help.setText(tr("A mesa ficou fora de alcance. Experimente a pose Em pé."))
            return
        points, table = result
        if not self.replace(points):
            return
        self.board.pin_hands = sides
        self.board.table, self.board.show_table = table, True
        self.sync_supports()
        self.board.select("chest")

    def mirror_pose(self):
        if not self.replace(reflected(self.board.points)):
            return
        def mirror(sides):
            return tuple(s for s, other in (("l_", "r_"), ("r_", "l_")) if other in sides)
        self.board.pin_hands = mirror(self.board.pin_hands)
        self.board.pin_feet = mirror(self.board.pin_feet)
        if self.board.table is not None:
            x, y, z, angle = self.board.table
            self.board.table = [rig.WIDTH - x, y, z, -angle]
        self.sync_supports()

    def support_summary(self):
        feet = self.board.pin_feet
        labels = []
        if feet:
            labels.append(tr("Pés") if len(feet) == 2 else (tr("Pé esq.") if "l_" in feet else tr("Pé dir.")))
        if self.board.pin_hands:
            labels.append(tr("Mãos") if len(self.board.pin_hands) == 2 else
                          (tr("Mão esq.") if "l_" in self.board.pin_hands else tr("Mão dir.")))
        self.supports.summary((" · ".join(labels) or tr("Livres")) if self.board.linked else tr("Desligados"))
        self.update_tip()
        if self.board.linked and len(feet) == 1:
            name = tr("esquerdo") if "l_" in feet else tr("direito")
            self.ground_btn.setText(tr("Apoiar pé %s") % name)
            self.ground_btn.setToolTip(tr("Leva só o pé %s ao chão. A outra perna fica livre.") % name)
        else:
            self.ground_btn.setText(tr("Pés no chão"))
            self.ground_btn.setToolTip(tr("Apoia as duas solas no chão, ajustando os joelhos.")
                                       if feet and self.board.linked else
                                       tr("Move o corpo inteiro até o pé mais baixo tocar o chão."))

    def update_tip(self):
        key = self.board.active
        b = self.board
        if isinstance(self.board.contact, anatomy.Limit):
            text = anatomy.hint(self.board.contact)
            if (key.endswith("_foot") and anatomy.kneeling(b.points, key[:2], b.floor_level)
                    and b.points[key][2] > b.points[key[:2]+"ankle"][2]):
                text = tr("Joelho dobrado. Clique em Pés no chão para recolher os dedos sem torcer o pé.")
        elif self.board.contact:
            a, peer, b = self.board.contact
            if peer is not None:
                text = tr("Contato com %s. Ajuste a profundidade ou mova a figura para o lado.") % self.board.models[peer]["name"]
            else:
                names = {"head": tr("cabeça"), "torso": tr("tronco"), "upper_arm": tr("braço"), "forearm": tr("antebraço"),
                         "hand": tr("mão"), "thigh": tr("coxa"), "shin": tr("canela"), "foot": tr("pé")}
                parts = [names[name if name in names else name[2:]] for name in (a, b)]
                text = tr("Contato entre %s e %s. Gire a câmera ou ajuste a profundidade.") % tuple(parts)
        elif self.tools.isChecked() and self.pages.currentIndex() == 1:
            text = (tr("Arraste ou digite a porcentagem. As medidas valem para os dois lados.")
                    if self.measure_section.isChecked() else
                    tr("Ajuste o corpo selecionado. Salve em Meus manequins para usar em outras cenas."))
        elif self.tools.isChecked() and self.pages.currentIndex() == 2:
            text = tr("A posição vale para o manequim selecionado. A câmera vale para a cena inteira.")
        elif key in self.board.pins:
            if key.endswith("elbow"):
                text = tr("Cotovelo fixo. Arraste o pulso para mover o antebraço ou a ponta para girar a mão.")
            elif key.endswith("knee"):
                text = tr("Joelho fixo. Mova o tornozelo para girar a canela.")
            else:
                text = tr("Ponto fixo. Clique com o botão direito no quadrado roxo para soltá-lo.")
        elif not self.board.linked:
            text = tr("Livre permite esticar o corpo. Para voltar, escolha Articulado na barra superior.")
        elif not self.board.handles:
            text = tr("Mova com as setas. Mostre os pontos em Ferramentas → Cena → Câmera e exibição.")
        elif key in ("chest", "pelvis") and self.board.pin_hands:
            text = tr("Arraste o ponto para baixo. Os cotovelos dobram e as mãos ficam no lugar.")
        elif len(self.board.pin_feet) == 1 and key.endswith(("pelvis", "_ankle", "_hip", "_foot", "_knee")):
            fixed, free = (tr("esquerdo"), tr("direito")) if "l_" in self.board.pin_feet else (tr("direito"), tr("esquerdo"))
            text = tr("Pé %s fixo ao mover a bacia. Para chutar, arraste o tornozelo %s.") % (fixed, free)
        elif key in ("pelvis", "l_foot", "r_foot") and all(
                anatomy.kneeling(b.points, s, b.floor_level) for s in ("l_", "r_")):
            if all(b.points[s+"foot"][2] < b.points[s+"ankle"][2] for s in ("l_", "r_")):
                text = tr("Baixe a cintura ou o tórax. Use Ferramentas → Pose → Apoios → Mãos no chão.")
            elif b.realistic:
                text = tr("Os joelhos estão perto do chão. Clique em Pés no chão para recolher os pés.")
            else:
                text = tr("Para recolher os pés, escolha Realista e clique em Pés no chão.")
        elif key == "pelvis":
            text = (tr("Arraste a pélvis para agachar. Clique com o botão direito em um ponto para fixar ou soltar.")
                    if self.board.pin_feet else tr("Arraste o ponto laranja para mover o corpo inteiro."))
        elif key.endswith("wrist") and key[:2] + "elbow" in self.board.pins:
            text = tr("O pulso gira em torno do cotovelo fixo. Arraste a ponta da mão para girar só a palma.")
        elif key.endswith(("wrist", "ankle")):
            text = (tr("Arraste o pulso para dobrar o cotovelo. Fixe a mão em Ferramentas → Pose → Apoios.")
                    if key.endswith("wrist") else tr("Arraste o tornozelo para dobrar o joelho."))
        elif key.endswith(("elbow", "knee")):
            if self.board.realistic:
                text = (tr("Dobre o braço pelo pulso. O anel azul indica o limite do movimento.")
                        if key.endswith("elbow") else
                        tr("Dobre a perna pelo tornozelo. O anel azul indica o limite do movimento."))
            else:
                text = tr("Arraste para girar. Inverta a dobra em Ferramentas → Pose → Ajustes da pose.")
        elif key.endswith("foot") and self.board.realistic:
            text = tr("A ponta gira o pé. Para dobrar a perna, mova o tornozelo. Para ajoelhar, escolha Pose inicial → De joelhos.")
        elif key.endswith(("hand", "foot")):
            text = tr("Arraste a ponta para girar. Profundidade fica em Ferramentas → Pose → Ajustes da pose.")
        elif key.endswith("hip"):
            text = tr("Arraste para inclinar a bacia. O ponto central move a pélvis.")
        elif key == "head":
            text = tr("Arraste o ponto laranja para inclinar a cabeça.")
        else:
            text = tr("Arraste o ponto laranja para inclinar o tronco.")
        self.help.setText(text)

    def toggle_floor(self, show):
        self.board.show_floor = show
        self.board.update()

    def ground(self):
        self.finish_gesture()
        points = self.board.points
        x, y, z = points["pelvis"]
        lifted = self.board.models[self.board.index]["y"] != 0
        offsets = tuple(self.board.floor_level - h for h in floor3d.soles(points, self.foot_size()))
        placed = points
        # Em apoio único, aproximar o pé da bacia quando falta alcance
        # preserva o gesto da perna livre também no modo Articulado.
        if self.board.realistic or (self.board.linked and len(self.board.pin_feet) == 1):
            b = self.board
            b.set_contact()
            try:
                placed = grounding.settle(b.members(), b.index, b.protect)
            except ValueError as exc:
                self.help.setText(str(exc))
                return
            self.update_tip()
        elif self.board.pin_feet and self.board.linked:
            if any(abs(d) > 1e-6 for d in offsets):
                placed = rig3d.plant(points, offsets, self.board.pin_hands)
        elif abs(min(offsets)) > 1e-6:
            placed = rig3d.move(points, "pelvis", x, y + min(offsets), z,
                                pin_hands=self.board.pin_hands if self.board.linked else ())
        if lifted or placed != points:
            if not self.replace(placed):
                return
            if lifted:
                self.board.change_position(y=0)
        self.floor.setChecked(True)

    def foot_size(self):
        item = self.board.models[self.board.index]
        return item.get("proportions", {}).get("foot", 100) / 100

    def _fit_preset(self, points):
        settings = self.board.models[self.board.index].get("proportions", {})
        pose = proportions.resize(points, {}, settings, pin_feet=False) if settings else points
        if pose is None:
            self.help.setText(tr("As medidas não cabem nesta pose. Reduza os comprimentos ou escolha outra pose."))
        return pose

    def restore(self):
        pose = self._fit_preset(rig3d.restore(self.board.points))
        if pose is not None and self.replace(pose):
            if not self.board.realistic:
                self.mode.setCurrentIndex(0)

    def toggle_handles(self, show):
        self.board.handles = show
        self.visual.summary("" if show else tr("Sem pontos"))
        self.update_tip()
        self.board.update()

    def simplify(self, check):
        self.board.wire = check
        self.board.update()

    def choose(self, i):
        self.board.select(self.joint.itemData(i))
        self.board.setFocus()

    def load_pose(self, i):
        if self.presets.itemData(i) == "gallery":
            self.presets.setCurrentIndex(0)
            self.open_poses()
            return
        if 0 < i <= self.presets.findData("fours"):
            fours = self.presets.itemData(i) == "fours"
            kneeling = fours or self.presets.itemData(i) == "kneel"
            pose = self._fit_preset(rig3d.preset(0 if kneeling else i - 1))
            if pose is not None:
                if kneeling:
                    model = self.board.models[self.board.index]
                    shape = tuple(model.get(k, 0) for k in ("base", "fat", "muscle"))
                    pose = grounding.kneel(pose, shape, model.get("proportions", {}))
                level = floor3d.ground_y(pose, self.foot_size())
                if fours:
                    pose = grounding.on_fours(pose, level, shape, model.get("proportions", {}))
                    if pose is None:
                        self.presets.setCurrentIndex(0)
                        self.help.setText(tr("As mãos não alcançam o chão com estas medidas. Experimente De joelhos."))
                        return
                if self.replace(pose, level) and kneeling:
                    b = self.board
                    if fours:
                        b.pin_hands = b.pin_feet = ("l_", "r_")
                        self.sync_supports()
                        self.center_supports()
                    b.select("chest" if fours else "pelvis")
                    if b.protect:
                        guard = collision.Guard(b.members(), b.index)
                        contacts = guard.contacts(b.points)
                        if contacts:
                            hit = max(contacts, key=contacts.get)
                            b.set_contact(hit, guard.touch(b.points, hit))
            self.presets.setCurrentIndex(0)

    def replace(self, points, level=None):
        if not self.board.allows(points):
            self.pin_warning()
            return False
        self.record(self.board.points)
        if self.board.quad:
            self.board.quad.fit()
            if len(self.board.models) > 1:
                self.board.defer_detail()
        if level is not None:
            self.board.floor_level = level
            self.board.frame = None
            self.board.table, self.board.pin_hands = None, ()
            self.sync_supports()
        self.board.points = copy_points(points)
        self.board._foot_axes.clear()
        self.board.set_contact()
        self.point_status()
        self.board.update()
        self.board.setFocus()
        return True

    def history_buttons(self):
        self.undo_btn.setEnabled(bool(self.previous))
        self.redo_btn.setEnabled(bool(self.future))

    def snapshot(self, points):
        b = self.board
        return (deepcopy(b.members(points)), b.index, b.frame, b.yaw, b.pitch, b.active)

    def record(self, state):
        self.push_history(self.snapshot(state))

    def push_history(self, snapshot):
        self.previous.append(snapshot)
        del self.previous[:-80]
        self.future.clear()
        self.history_buttons()

    def _step(self, origin, target):
        if origin and self.board.anchor is None and self.board.placing is None:
            target.append(self.snapshot(self.board.points))
            models, index, frame, yaw, pitch, key = origin.pop()
            self.board.load_members(models, index)
            self.board.frame = frame if (self.board.yaw, self.board.pitch) == (yaw, pitch) else None
            self.board.select(key)
            self.sync_models()
            self.history_buttons()
            self.board.update()
            self.board.setFocus()

    def undo(self):
        self._step(self.previous, self.future)

    def redo(self):
        self._step(self.future, self.previous)
