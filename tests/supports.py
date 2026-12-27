"""Apoios independentes, caneta de perfil e persistência no Krita."""
from copy import deepcopy
from math import dist
from pathlib import Path
import runpy

from PyQt5.QtCore import QEvent, QPointF, Qt
from tracoguia import anatomy, collision, floor3d, guides, layers
from tracoguia.editor import PoseEditor
from tracoguia.panel import StudyDock, new_document

tablet = runpy.run_path(str(Path(__file__).with_name("contacts.py")))["tablet"]


def drag(board, key, target):
    board.select(key)
    start = board.dot(key)
    u, v, _ = board.camera().project(target)
    scale, ox, oy = board.transform()
    end = QPointF(ox + scale*u, oy + scale*v)
    for event, pos in ((QEvent.TabletPress, start), (QEvent.TabletMove, end),
                       (QEvent.TabletRelease, end)):
        tablet(board, event, pos)
    assert board.active == key and dist(board.points[key], target) < 1.e-5


def check_controls(e, pinned):
    assert e.board.pin_feet == pinned
    assert tuple(side for side, c in e.foot_checks.items() if c.isChecked()) == pinned


def example(shot):
    e = PoseEditor(guides.default())
    e.resize(880, 780)
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.show()
    e.mode.setCurrentText("Realista")
    e.foot_checks["r_"].click()
    b = e.board
    original = b.points
    for key, target in (
        ("r_ankle", (359, 345, 334)), ("pelvis", (245, 423, -18)),
        ("chest", (241, 254, -46)), ("head", (243, 118, -70)),
        ("l_wrist", (142, 362, 99)), ("l_wrist", (165, 289, 115)), ("l_wrist", (206, 212, 109)),
        ("r_wrist", (407, 321, 44)), ("r_wrist", (394, 244, 37)), ("r_wrist", (326, 200, 46)),
    ):
        b.select(key)
        b.points = b.solve(b.points, target)
    assert all(b.points[k] == original[k] for k in ("l_foot", "l_ankle"))
    assert b.points["r_ankle"][1] < b.points["pelvis"][1]
    assert not anatomy.excess(b.points, b.floor_level, support=True)
    assert not collision.Guard(b.members(), 0).contacts(b.points)
    b.select("r_ankle")
    e.set_camera(63, 3)
    e.point_status()
    shot(e, "chute")
    cfg = b.config()
    cfg["parts"] = guides.BODY + ["floor"]
    e.reject()
    doc = new_document()
    doc.setBatchmode(True)
    try:
        layers.attach(doc, cfg, 62)
        doc.waitForDone()
        assert doc.saveAs(str(Path("local/Chute.kra").resolve()))
        doc.waitForDone()
    finally:
        doc.close()


def compact(shot):
    e = PoseEditor(guides.default())
    e.resize(780, 640)
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.show()
    e.grab()
    initial = e.board.width()
    assert e.sidebar.isHidden()
    e.tools.click()
    for i, last in enumerate((e.adjust, e.reset_measures, e.visual)):
        e.pages.setCurrentIndex(i)
        if i == 1:
            e.measure_section.click()
        shot(e, "compacto-%d" % i)
        area = e.pages.currentWidget()
        assert area.horizontalScrollBar().maximum() == 0
        assert last.isVisible() and e.apply_btn.isVisible() and e.undo_btn.isVisible()
        assert e.views.geometry().right() < e.undo_btn.geometry().left()
        assert e.board.width() < initial and e.tools.isChecked()
        # Com fontes maiores a rolagem vertical mantém a última ação acessível.
        area.ensureWidgetVisible(last, 0, 0)
        pos = last.mapTo(area.viewport(), last.rect().bottomRight())
        assert area.viewport().rect().contains(pos)
    e.reject()


def test(app, shot, log):
    compact(shot)
    log("PASS abas em janela compacta, vista da câmera e acesso aos últimos controles")
    both = ("l_", "r_")
    for side, free, name in (("l_", "r_", "esquerdo"), ("r_", "l_", "direito")):
        e = PoseEditor(guides.default())
        e.resize(830, 780)
        e.setAttribute(Qt.WA_DontShowOnScreen)
        e.show()
        e.tools.click()
        b = e.board
        check_controls(e, both)
        assert e.supports.isChecked() and e.foot_checks[side].isVisible()
        e.foot_checks[free].click()
        check_controls(e, (side,))
        assert e.ground_btn.text() == "Apoiar pé " + name
        e.undo()
        check_controls(e, both)
        e.redo()
        check_controls(e, (side,))
        e.view_preset(3)
        e.grab()
        e.collision_check.click()
        drag(b, "pelvis", (300, 478, 16))
        assert all(abs(y - b.floor_level) < 1.e-5 for y in floor3d.soles(b.points))
        e.undo()
        e.collision_check.click()
        e.mode.setCurrentIndex(1)
        assert not any(c.isEnabled() for c in e.foot_checks.values())
        e.mode.setCurrentText("Realista")
        assert all(c.isEnabled() for c in e.foot_checks.values())
        e.view_preset(3)
        e.grab()
        p = deepcopy(b.points)
        key = free + "ankle"
        drag(b, key, (p[key][0], 442, 328))
        pose = deepcopy(b.points)
        assert not anatomy.excess(pose)
        e.ground_btn.click()
        assert b.points == pose
        # Trocar para a perna que já está no ar não deve jogar o
        # tronco para o chão tentando alcançar um ponto distante.
        e.mode.setCurrentText("Articulado")
        e.foot_checks[side].click()
        e.foot_checks[free].click()
        e.ground_btn.click()
        assert all(abs(y - b.floor_level) < 1.e-5 for y in floor3d.soles(b.points))
        assert dist(pose["pelvis"], b.points["pelvis"]) <= 30
        e.undo()
        e.undo()
        e.undo()
        assert b.points == pose
        check_controls(e, (side,))
        e.mode.setCurrentText("Realista")
        e.set_camera(-61 if free == "r_" else 61, 5)
        shot(e, "apoio-" + name)
        e.view_preset(3)
        drag(b, "pelvis", (300, 460, 12))
        for part in ("ankle", "foot"):
            assert b.points[side+part] == p[side+part]
        assert b.points[side+"knee"] != p[side+"knee"]
        assert abs(b.points[key][1] - pose[key][1] - 47) < 1.e-6
        assert not anatomy.excess(b.points)
        e.mirror_pose()
        check_controls(e, (free,))
        e.undo()
        check_controls(e, (side,))
        e.undo()
        assert b.points == pose
        e.set_camera(-61 if free == "r_" else 61, 5)
        cfg = b.config()
        assert guides.valid(cfg) and cfg["support_foot"] == side
        assert not guides.valid(dict(cfg, pin_feet=False))
        for bad in (["l_"], "ambos", None, 1):
            assert not guides.valid(dict(cfg, support_foot=bad))
        panel = StudyDock()
        panel.sync.stop()
        panel._loading = True
        panel._load(cfg)
        assert panel._values()[0]["support_foot"] == side
        panel.close()
        e.add_model(True)
        check_controls(e, (side,))
        e.foot_checks[side].click()
        check_controls(e, ())
        e.foot_checks[free].click()
        check_controls(e, (free,))
        e.switch_model(0)
        check_controls(e, (side,))
        two = b.config()
        assert guides.valid(two) and [m["support_foot"] for m in two["scene"]["models"]] == [side, free]
        e.reject()
    log("PASS chute dos dois lados com caneta, apoio único, espelhamento, histórico e painel")

    output = str(Path("local/Dois apoios.kra").resolve())
    doc = app.createDocument(960, 780, "Apoios", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    try:
        layers.attach(doc, two, 68)
        doc.waitForDone()
        assert doc.saveAs(output)
        doc.waitForDone()
    finally:
        doc.close()
    doc = app.openDocument(output)
    try:
        doc.waitForDone()
        saved = deepcopy(layers.lookup(doc)[1]["config"])
    finally:
        doc.close()
    again = PoseEditor(saved)
    check_controls(again, ("r_",))
    again.switch_model(1)
    check_controls(again, ("l_",))
    again.switch_model(0)
    check_controls(again, ("r_",))
    again.reject()
    log("PASS apoios diferentes por manequim depois de reabrir o KRA")
    example(shot)
    log("PASS estudo de chute com apoio esquerdo, sem colisões nem excessos anatômicos")
