"""Teste de integração dos controles de corpo e criação de um estudo editável."""
from copy import deepcopy
from math import dist
from pathlib import Path

from PyQt5.QtCore import QPointF

from tracoguia import floor3d, guides, layers, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.panel import StudyDock


def test(app, shot, log):
    editor = PoseEditor(guides.default())
    editor.resize(850, 850)
    b = editor.board
    old = deepcopy(b.config())
    editor.pages.setCurrentIndex(1)
    assert editor.physique.isChecked()
    editor.base_box.setCurrentIndex(1)
    assert b.members()[0]["base"] == 1
    editor.positions["fat"][0].setValue(-58)
    editor.positions["muscle"][0].setValue(90)
    single = b.config()
    assert guides.valid(single) and single["points"] == old["points"]
    assert guides.dimensions(single) == guides.dimensions(old)
    assert layers.render(600, 840, single) != layers.render(600, 840, old)
    shot(editor, "corpo-unico")
    editor.reset_body.click()
    assert b.config() == old
    editor.undo()
    assert b.config() == single
    editor.redo()
    assert b.config() == old
    editor.undo()
    editor.add_btn.click()
    assert editor.base_box.currentIndex() == 0 and editor.positions["fat"][0].value() == 0
    editor.switch_model(0)
    assert editor.base_box.currentIndex() == 1 and editor.positions["fat"][0].value() == -58
    editor.duplicate_btn.click()
    assert b.members()[2]["muscle"] == 90
    editor.base_box.setCurrentIndex(2)
    editor.positions["fat"][0].setValue(62)
    assert b.members()[0]["fat"] == -58
    editor.load_pose(3)
    assert b.members()[2]["fat"] == 62 and b.members()[2]["base"] == 2
    # O mesmo ajuste deve funcionar com apoio na mesa e elevação diferente de zero.
    editor.load_pose(1)
    editor.table_btn.click()
    hands = tuple(b.pin_hands)
    assert hands and b.table
    editor.positions["y"][0].setValue(85)
    for height in (25, 65, 143, 200):
        editor.positions["scale"][0].setValue(height)
        m = b.members()[b.index]
        local = b.camera()
        assert b.pin_hands == hands
        assert abs(local.transform.world((300, local.transform.local_floor, 0))[1] - scene3d.FLOOR) < .001
        for side in hands:
            assert abs(local.transform.world(b.points[side+"wrist"])[1] -
                       local.transform.world(b.table[:3])[1]) < 15 * height / 100
    editor.reset_body.click()
    assert b.pin_hands == hands and b.members()[b.index]["y"] == 85
    editor.reject()
    log("PASS corpo individual, silhueta, seleção, restaurar, histórico, nova pose e cópia")

    # As quatro pessoas estão à mesma profundidade e com as solas no mesmo piso.
    models = [scene3d.model(dict(guides.default(), x=x, base=base, scale=height, fat=fat,
                                 muscle=muscle), i)
              for i, (x, base, height, fat, muscle) in enumerate((
                  (-498, 0, 84, -85, -65), (-170, 1, 105, -45, 96),
                  (166, 2, 92, 5, 20), (501, 0, 101, 95, -30)))]
    for m in models:
        m["parts"].append("floor")
    cfg = scene3d.pack(models, 1, 0, 9)
    assert guides.valid(cfg)
    for field, bad in (("base", 3), ("base", True), ("fat", -101), ("muscle", 101),
                       ("fat", None), ("scale", 0), ("scale", 201), ("muscle", 1.5)):
        invalid = deepcopy(cfg)
        invalid["scene"]["models"][3][field] = bad
        assert not guides.valid(invalid)
    for yaw, pitch in ((0, 0), (53, 22), (110, -32), (180, 83)):
        view = scene3d.View(models, yaw, pitch)
        for m, local in zip(models, view.views):
            for p in m["points"].values():
                assert dist(p, local.unproject(*local.project(p))) < 1e-6
            for foot in floor3d._feet(m["points"]):
                assert abs(max(local.transform.world(v)[1] for row in foot for v in row)
                           - scene3d.FLOOR) < .01
    editor = PoseEditor(cfg)
    editor.resize(1190, 850)
    editor.pages.setCurrentIndex(1)
    assert editor.physique.isChecked()
    shot(editor, "tipos-de-corpo")
    editor.set_camera(-27, 14)
    editor.switch_model(2)
    shot(editor, "corpos-giro")
    b = editor.board
    before = deepcopy(b.members())
    b.select("r_wrist")
    start = b.dot("r_wrist")
    b.press(start)
    b.drag(start + QPointF(28, -39))
    b.release()
    assert b.points != before[2]["points"] and b.members()[1] == before[1]
    editor.undo()
    assert b.members() == before
    editor.reject()
    log("PASS quatro biotipos, projeção, arraste, validação e apoio dos pés")

    doc = app.createDocument(1800, 1575, "Tipos de corpo", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
    assert paper.setPixelData(b"\xf9\xfd\xff\xff" * (1800 * 1575), 0, 0, 1800, 1575)
    paper.setLocked(True)
    layers.attach(doc, cfg, 74)
    doc.waitForDone()
    doc.thumbnail(960, 840).save("local/corpos-guia.png")
    path = str(Path("local/Tipos de corpo.kra").resolve())
    assert doc.saveAs(path)
    doc.waitForDone()
    doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    panel = StudyDock()
    panel._doc = lambda: doc
    panel._first_study = False
    panel._sync()
    assert panel._values()[0] == layers.lookup(doc)[1]["config"]
    panel.top.setCurrentIndex(2)
    doc.waitForDone()
    saved = layers.lookup(doc)[1]["config"]
    for m, item in zip(models, saved["scene"]["models"]):
        for key in ("scale", "base", "fat", "muscle"):
            assert item[key] == m[key]
    assert saved["scene"]["models"][1]["top"] == 2
    editor = PoseEditor(saved)
    editor.resize(1190, 850)
    editor.pages.setCurrentIndex(1)
    assert editor.physique.isChecked()
    shot(editor, "corpo-roupa")
    editor.reject()
    panel._doc = lambda: None
    doc.setModified(False)
    doc.close()
    log("PASS altura e corpo persistentes no KRA e ao trocar roupa")
