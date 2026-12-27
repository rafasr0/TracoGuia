"""Integração do editor com a cena e o KRA de vários manequins."""
from copy import deepcopy
from math import dist
from pathlib import Path
import runpy

from PyQt5.QtCore import QEvent, QPointF, QTimer, Qt
from PyQt5.QtGui import QTabletEvent
from tracoguia import floor3d, guides, layers, rig3d, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.panel import StudyDock


def test(app, shot, log, data):
    models = runpy.run_path("tests/conjunto.py")["example"]()
    for model in models:
        model["parts"].append("floor")
    cfg = scene3d.pack(models, 0, 0, -14)
    assert guides.valid(cfg)
    for key, bad in (("active", -1), ("active", 4), ("models", [])):
        assert not guides.valid(dict(cfg, scene=dict(cfg["scene"], **{key:bad})))
    for key, bad in (("x", float("nan")), ("z", 8000), ("points", {}), ("scene", {})):
        malformed = deepcopy(cfg)
        malformed["scene"]["models"][1][key] = bad
        assert not guides.valid(malformed)

    multi = PoseEditor(cfg)
    multi.resize(1060, 800)
    board = multi.board
    shot(multi, "quatro-3d")
    multi.arrange.click()
    shot(multi, "quatro-posicao")
    multi.arrange.click()
    for i in range(4):
        multi.switch_model(i)
        assert board.index == i and board.points == models[i]["points"]
        assert board.config()["scene"]["models"] == models
    for yaw in (-180, -95, -35, 0, 60, 130, 180):
        for pitch in (-85, -42, 0, 24, 85):
            view = scene3d.View(models, yaw, pitch)
            for m, local in zip(models, view.views):
                assert local.camera is view.camera
                for v in m["points"].values():
                    u, w, depth = local.project(v)
                    assert -180 < u < 780 and 0 < w < 840
                    assert dist(v, local.unproject(u, w, depth)) < 1e-6
                low = max(local.transform.world(v)[1] for foot in floor3d._feet(m["points"])
                          for ring in foot for v in ring)
                assert abs(low - scene3d.FLOOR) < 1e-5
    multi.set_camera(-52, 18)
    shot(multi, "quatro-giro")
    multi.set_camera(145, 22)
    shot(multi, "quatro-costas")
    multi.wire.click()
    shot(multi, "quatro-estrutura")
    multi.wire.click()
    assert board.members() == models
    multi.reject()
    log("PASS 4 corpos, 35 vistas, projeção inversa no referencial de cada corpo, chão e câmera comuns")

    dialog = PoseEditor(guides.default())
    dialog.resize(920, 780)
    b = dialog.board
    shot(dialog,"adicionar")
    dialog.table_btn.click()
    first = deepcopy(b.members()[0])
    dialog.add_btn.click()
    assert b.index == 1 and b.members()[0] == first and b.table is None and not b.pin_hands
    dialog.load_pose(5)
    assert b.points == rig3d.preset(4) and b.members()[0] == first
    dialog.positions["turn"][0].setValue(-46)
    dialog.positions["z"][0].setValue(240)
    dialog.positions["y"][0].setValue(30)
    dialog.positions["x"][0].setValue(291)
    assert b.members()[1]["turn"] == -46 and b.members()[0] == first
    dialog.ground_btn.click()
    assert b.members()[1]["y"] == 0 and b.members()[0] == first
    dialog.undo()
    assert b.members()[1]["y"] == 30
    dialog.duplicate_btn.click()
    assert len(b.models) == 3 and b.index == 2
    previous = deepcopy(b.members()[1])
    assert b.points == previous["points"]
    dialog.set_camera(37, 9)
    b.select("r_wrist")
    pointer = b.dot("r_wrist")
    b.press(pointer)
    b.drag(pointer + QPointF(-43, 60))
    b.release()
    assert b.points != previous["points"] and b.members()[1] == previous and b.members()[0] == first
    edited = b.members()
    dialog.remove_btn.click()
    assert len(b.models) == 2 and b.index == 1
    dialog.undo()
    assert b.members() == edited and b.index == 2
    dialog.redo()
    assert len(b.models) == 2 and b.index == 1
    dialog.switch_model(0)
    assert b.pin_hands and b.table and b.members()[0] == first
    dialog.undo()
    assert b.members() == edited and b.index == 2
    dialog.reject()
    log("PASS adicionar, trocar, duplicar, mover, girar, articular, remover, desfazer, refazer e apoios independentes")

    drag = PoseEditor(guides.default())
    drag.resize(1000, 820)
    drag.add_btn.click()
    b = drag.board
    before = deepcopy(b.members())
    b.camera()
    other = b.view.views[0]
    pt = before[0]["points"]["chest"]
    x, y, _ = other.project(pt)
    k, ox, oy = b.transform()
    start = QPointF(ox + x*k, oy + y*k)
    assert b.body_at(start) == 0
    for what, pos in ((QEvent.TabletPress, start), (QEvent.TabletMove, start + QPointF(-76, 68)),
                      (QEvent.TabletRelease, start + QPointF(-76, 68))):
        evt = QTabletEvent(what, pos, pos, QTabletEvent.Stylus, QTabletEvent.Pen, .7, 0, 0, 0., 0., 0,
                           Qt.NoModifier, 42, Qt.LeftButton, Qt.LeftButton)
        b.tabletEvent(evt)
    assert b.index == 0 and b.members()[0]["x"] < 0 and b.members()[0]["z"] > 0
    assert b.members()[1] == before[1] and b.points == before[0]["points"]
    drag.undo()
    assert b.members() == before
    drag.redo()
    assert b.members()[0]["x"] < 0
    drag.reject()
    log("PASS seleção por toque e arraste da figura no chão com caneta simulada")

    doc = app.createDocument(2048, 1792, "Cena 3D", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
    assert paper.setPixelData(b"\xf9\xfd\xff\xff" * (2048 * 1792), 0, 0, 2048, 1792)
    paper.setLocked(True)
    guide, ink = layers.attach(doc, cfg, 74)
    doc.waitForDone()
    doc.thumbnail(960, 840).save("local/quatro-guia.png")
    path = str(Path("local/Cena 3D.kra").resolve())
    assert doc.saveAs(path)
    doc.waitForDone()
    doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    guide, state = layers.lookup(doc)
    assert len(state["config"]["scene"]["models"]) == 4
    panel = StudyDock()
    panel._doc = lambda: doc
    panel._first_study = False
    panel._sync()
    assert panel._values()[0] == state["config"]
    ink = next(node for node in doc.rootNode().childNodes() if node.name() == layers.INK)
    assert ink.setPixelData(b"\x01\x22\x44\xff"*64, 15, 25, 64, 1)
    drawing, old = data(doc, ink), data(doc, guide)

    def choose(accept):
        d = next(d for d in panel.findChildren(PoseEditor) if d.isVisible())
        d.switch_model(2)
        if accept:
            d.apply_btn.click()
        else:
            d.remove_model()
            d.reject()
    QTimer.singleShot(80, lambda: choose(False))
    panel.edit_pose()
    assert panel._values()[0] == state["config"]
    QTimer.singleShot(80, lambda: choose(True))
    panel.edit_pose()
    doc.waitForDone()
    assert panel.scene["active"] == 2
    assert data(doc, guide) == old
    panel.top.setCurrentIndex(2)
    doc.waitForDone()
    changed = layers.lookup(doc)[1]["config"]["scene"]["models"]
    assert [m["top"] for m in changed] == [0,0,2,0] and data(doc, guide) != old
    assert data(doc, ink) == drawing
    log("PASS aplicar, cancelar, seleção sem alterar pixels, roupa independente e tinta intacta")
    file = str(Path("local/validar-multi.kra").resolve())
    doc.setBatchmode(True)
    assert doc.saveAs(file)
    doc.waitForDone()
    panel._doc = lambda: None
    doc.close()
    doc = app.openDocument(file)
    doc.waitForDone()
    c = layers.lookup(doc)[1]["config"]
    assert c["scene"]["models"] == changed and c["scene"]["active"] == 2
    again = PoseEditor(c)
    again.switch_model(1)
    assert again.board.members()[2]["top"] == 2
    again.reject()
    doc.setModified(False)
    doc.close()
    log("PASS cena 3D salva, reaberta, editada e reaberta novamente")
