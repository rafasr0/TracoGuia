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


def _scales(models):
    return [m.get("scale", 100) for m in models]


def _normalized(value):
    """Uma cena da versão anterior pode omitir o tamanho padrão."""
    if isinstance(value, list):
        return [_normalized(item) for item in value]
    if isinstance(value, dict):
        result = {k: _normalized(v) for k, v in value.items()}
        if "points" in value and "name" in value:
            result.setdefault("scale", 100)
        return result
    return value


def _test_sizes(shot, log):
    dialog = PoseEditor(guides.default())
    dialog.resize(1140, 840)
    b = dialog.board
    slider = dialog.positions["scale"][0]
    assert (slider.minimum(), slider.maximum(), slider.value()) == (25, 200, 100)
    dialog.add_btn.click()
    assert b.index == 1 and _scales(b.members()) == [100, 100]
    first = deepcopy(b.members()[0])
    slider.setSliderDown(True)
    for value in (25, 200, 125):
        slider.setValue(value)
        assert _scales(b.members()) == [100, value] and guides.valid(b.config())
        assert _normalized(b.members()[0]) == _normalized(first)
    slider.setSliderDown(False)
    # Mesmo com muitos eventos intermediários, o arraste é uma única ação.
    dialog.undo()
    assert b.index == 1 and slider.value() == 100 and _scales(b.members()) == [100, 100]
    dialog.redo()
    assert slider.value() == 125 and _scales(b.members()) == [100, 125]
    dialog.duplicate_btn.click()
    assert b.index == 2 and slider.value() == 125 and _scales(b.members()) == [100, 125, 125]
    slider.setValue(60)
    # Na captura as três figuras estão lado a lado, à mesma distância da câmera.
    for i, x in ((2, -365), (1, 365)):
        dialog.switch_model(i)
        dialog.positions["x"][0].setValue(x)
        dialog.positions["z"][0].setValue(0)
    dialog.switch_model(0)
    assert slider.value() == 100
    slider.setValue(90)
    models = b.members()
    assert _scales(models) == [90, 125, 60]
    assert all(m["points"] == first["points"] for m in models)
    assert all(m["z"] == 0 and m["turn"] == 0 for m in models)
    # Mesma pose em profundidade zero. Ombro e tornozelo ficam no mesmo plano.
    view = scene3d.View(models, 0, 0)
    heights = []
    for i, (m, local) in enumerate(zip(models, view.views)):
        factor = m["scale"] / 100
        p = m["points"]
        shoulder, ankle = p["l_shoulder"], p["l_ankle"]
        distance = dist(local.transform.world(shoulder), local.transform.world(ankle))
        assert abs(distance - dist(shoulder, ankle) * factor) < 1e-5
        heights.append(dist(local.project(shoulder)[:2], local.project(ankle)[:2]) / factor)
        for foot in floor3d._feet(p):
            sole = max(local.transform.world(v)[1] for row in foot for v in row)
            assert abs(sole - scene3d.FLOOR) < 1e-5
        dialog.switch_model(i)
        assert b.index == i and slider.value() == m["scale"]
        for pt in p.values():
            assert dist(pt, local.unproject(*local.project(pt))) < 1e-6
        assert b.body_at(b.dot("chest")) == i
    assert max(heights) - min(heights) < 1e-5
    # Mede a tinta efetiva da guia em três faixas, uma por figura.
    image = layers.render(960, 840, b.config())
    alpha = image.constBits().asstring(image.byteCount())[3::4]
    centers = [round(480 + .97 * (v.project(m["points"]["pelvis"])[0] - 300))
               for m, v in zip(models, view.views)]
    spans = []
    for center in centers:
        ys = [y for y in range(840) if any(alpha[y*960+center-96:y*960+center+96])]
        assert ys
        spans.append(ys[-1] - ys[0])
    assert spans[2] < spans[0] < spans[1], spans
    dialog.switch_model(1)
    dialog.pages.setCurrentIndex(1)
    assert dialog.physique.isChecked()
    shot(dialog, "tamanhos")
    dialog.reject()
    log("PASS tamanhos individuais, histórico do slider, cópia, projeção, solas e altura na guia")


def test(app, shot, log, data):
    models = runpy.run_path("tests/conjunto.py")["example"]()
    for model in models:
        model["parts"].append("floor")
    cfg = scene3d.pack(models, 0, 0, -14)
    assert guides.valid(cfg)
    for key, bad in (("active", -1), ("active", 4), ("models", [])):
        assert not guides.valid(dict(cfg, scene=dict(cfg["scene"], **{key:bad})))
    for key, bad in (("x", float("nan")), ("z", 8000), ("points", {}), ("scene", {}),
                     ("scale", 24), ("scale", 201), ("scale", 79.5), ("scale", "85")):
        malformed = deepcopy(cfg)
        malformed["scene"]["models"][1][key] = bad
        assert not guides.valid(malformed)

    multi = PoseEditor(cfg)
    multi.resize(1060, 800)
    board = multi.board
    assert multi.positions["scale"][0].value() == 100
    shot(multi, "quatro-3d")
    multi.pages.setCurrentIndex(2)
    shot(multi, "quatro-posicao")
    multi.pages.setCurrentIndex(0)
    for i in range(4):
        multi.switch_model(i)
        assert board.index == i and board.points == models[i]["points"]
        assert _normalized(board.config()["scene"]["models"]) == _normalized(models)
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
    assert _normalized(board.members()) == _normalized(models)
    multi.reject()
    log("PASS 4 corpos, 35 vistas, projeção inversa no referencial de cada corpo, chão e câmera comuns")
    _test_sizes(shot, log)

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
    assert _normalized(panel._values()[0]) == _normalized(state["config"])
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
    assert _normalized(panel._values()[0]) == _normalized(state["config"])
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

    def resize_models():
        d = next(d for d in panel.findChildren(PoseEditor) if d.isVisible())
        for index, size in ((1, 70), (2, 115)):
            d.switch_model(index)
            d.positions["scale"][0].setValue(size)
        d.apply_btn.click()

    dressed = data(doc, guide)
    QTimer.singleShot(80, resize_models)
    panel.edit_pose()
    doc.waitForDone()
    changed = layers.lookup(doc)[1]["config"]["scene"]["models"]
    assert _scales(changed) == [100, 70, 115, 100]
    assert data(doc, guide) != dressed and data(doc, ink) == drawing
    file = str(Path("local/validar-multi.kra").resolve())
    doc.setBatchmode(True)
    assert doc.saveAs(file)
    doc.waitForDone()
    panel._doc = lambda: None
    doc.close()
    doc = app.openDocument(file)
    doc.waitForDone()
    c = layers.lookup(doc)[1]["config"]
    assert _normalized(c["scene"]["models"]) == _normalized(changed) and c["scene"]["active"] == 2
    again = PoseEditor(c)
    assert again.positions["scale"][0].value() == 115
    for i, size in enumerate((100, 70, 115, 100)):
        again.switch_model(i)
        assert again.positions["scale"][0].value() == size
    assert again.board.members()[2]["top"] == 2
    again.reject()
    doc.setModified(False)
    doc.close()
    log("PASS cena 3D salva, reaberta, editada e reaberta novamente")
