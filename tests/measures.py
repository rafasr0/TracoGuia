"""Proporções por figura, gesto contínuo, troca de pose e arquivos KRA."""
from copy import deepcopy
from math import dist
from pathlib import Path

from PyQt5.QtCore import QPointF
from tracoguia import floor3d, guides, layers, rig3d, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.panel import StudyDock


def length(points, a, b):
    return dist(points[a], points[b])


def test(app, shot, log):
    editor = PoseEditor(guides.default())
    editor.resize(855, 825)
    b = editor.board
    old = deepcopy(b.config())
    editor.pages.setCurrentIndex(1)
    editor.measure_section.setChecked(True)
    assert len(editor.measures) == 15 and editor.measure_section.isChecked()
    bars = {name: pair[0] for name, pair in editor.measures.items()}
    assert all(bar.value() == 100 for bar in bars.values())
    data = layers.render(600, 840, old)
    bars["waist"].setValue(74)
    assert b.points == old["points"]
    assert layers.render(600, 840, b.config()) != data
    editor.undo()
    assert b.config() == old and bars["waist"].value() == 100
    editor.redo()
    assert bars["waist"].value() == 74
    bars["shoulders"].setValue(124)
    bars["hips"].setValue(92)
    for joint, factor in (("hip", .92), ("shoulder", 1.24)):
        a, c = "l_" + joint, "r_" + joint
        assert abs(length(b.points, a, c) / length(old["points"], a, c) - factor) < 1e-6
    original = deepcopy(b.config())
    head = bars["head"]
    head.setSliderDown(True)
    for value in (85, 132, 163, 135):
        head.setValue(value)
    head.setSliderDown(False)
    assert head.value() == 135
    editor.undo()
    assert b.config() == original
    editor.redo()
    shot(editor, "proporcoes-unico")
    editor.measure_group.setCurrentIndex(1)
    editor.measure_links["upper_arm"].setChecked(True)
    bars["forearm"].setValue(88)
    assert bars["upper_arm"].value() == 88
    editor.measure_links["upper_arm"].setChecked(False)
    editor.measures["forearm"][1].setValue(107)
    assert bars["forearm"].value() == 107 and bars["upper_arm"].value() == 88
    editor.measure_group.setCurrentIndex(2)
    ankles = tuple(b.points[s + "ankle"] for s in ("l_", "r_"))
    editor.measure_links["thigh"].setChecked(True)
    bars["shin"].setValue(112)
    assert bars["thigh"].value() == 112
    assert all(dist(b.points[s+"ankle"], p) < 1e-5 for s, p in zip(("l_", "r_"), ankles))
    before = floor3d.soles(b.points)
    for size in (65, 145):
        bars["foot"].setValue(size)
        assert all(abs(a - c) < 1e-6 for a, c in zip(before, floor3d.soles(b.points, editor.foot_size())))
    editor.positions["muscle"][0].setValue(38)
    editor.positions["scale"][0].setValue(90)
    editor.reset_measures.click()
    assert all(bar.value() == 100 for bar in bars.values())
    assert b.members()[0]["muscle"] == 38 and b.members()[0]["scale"] == 90
    editor.undo()
    assert bars["thigh"].value() == 112
    editor.load_pose(2)
    ref = rig3d.preset(1)
    for a, c, factor in (("l_hip","l_knee",1.12), ("l_elbow","l_wrist",1.07)):
        assert abs(length(b.points, a, c) / length(ref, a, c) - factor) < 1e-6
    editor.repair.click()
    assert abs(length(b.points, "r_shoulder", "r_elbow") /
               length(rig3d.preset(), "r_shoulder", "r_elbow") - .88) < 1e-6
    editor.reject()
    log("PASS 15 medidas, arraste, valores exatos, vínculos, apoios, histórico, pose inicial e reparo")

    editor = PoseEditor(guides.default())
    b = editor.board
    editor.table_btn.click()
    assert b.table
    hands = [b.points[s+"wrist"] for s in ("l_", "r_")]
    editor.measure_group.setCurrentIndex(1)
    editor.measures["forearm"][0].setValue(60)
    assert editor.measures["forearm"][0].value() > 60
    assert all(dist(b.points[s+"wrist"], v) < .001 for s, v in zip(("l_", "r_"), hands))
    assert guides.valid(b.config())
    editor.reject()

    editor = PoseEditor(guides.default())
    editor.resize(1180, 850)
    b = editor.board
    editor.positions["x"][0].setValue(-342)
    first = deepcopy(b.members()[0])
    editor.add_model()
    editor.positions["x"][0].setValue(0)
    for key, value in (("head", 158), ("shoulders", 86), ("torso", 90),
                       ("waist", 83), ("hips", 108), ("thigh", 85), ("shin", 86),
                       ("upper_arm", 86), ("forearm", 90), ("hand", 113)):
        editor.measures[key][0].setValue(value)
        assert editor.measures[key][0].value() == value, (key, value)
    second = deepcopy(b.members()[1])
    editor.add_model(True)
    assert b.members()[2]["proportions"] == second["proportions"]
    editor.positions["x"][0].setValue(342)
    editor.positions["z"][0].setValue(0)
    editor.reset_measures.click()
    for key, value in (("head", 90), ("shoulders", 128), ("chest", 116), ("waist", 88),
                       ("upper_arm", 117), ("forearm", 109), ("thigh", 110), ("shin", 114),
                       ("arm_width", 120), ("leg_width", 106)):
        editor.measures[key][0].setValue(value)
        assert editor.measures[key][0].value() == value, (key, value)
    editor.positions["muscle"][0].setValue(30)
    assert b.members()[:2] == [first, second]
    editor.switch_model(1)
    editor.set_camera(0, 8)
    editor.pages.setCurrentIndex(1)
    editor.measure_section.setChecked(True)
    shot(editor, "proporcoes")
    editor.measure_group.setCurrentIndex(1)
    shot(editor, "proporcoes-bracos")
    editor.measure_group.setCurrentIndex(2)
    shot(editor, "proporcoes-pernas")
    editor.resize(780, 640)
    editor.measure_group.setCurrentIndex(0)
    shot(editor, "proporcoes-compacto")
    editor.resize(1180, 850)
    cfg = deepcopy(b.config())
    assert guides.valid(cfg)
    for params in (1, {"head": True}, {"hip": 73}, {"neck": 800}, {"waist": []}):
        invalid = deepcopy(cfg)
        invalid["scene"]["models"][1]["proportions"] = params
        assert not guides.valid(invalid)
    editor.set_camera(-32, 22)
    b.select("r_wrist")
    start = b.dot("r_wrist")
    b.press(start)
    b.drag(start + QPointF(-25, -55))
    b.release()
    assert b.points != second["points"]
    assert abs(length(b.points, "r_elbow","r_wrist") -
               length(second["points"], "r_elbow","r_wrist")) < .001
    editor.reject()
    log("PASS medidas em 3 figuras, duplicação, edição na perspectiva e proteção de dados inválidos")

    models = cfg["scene"]["models"]
    for m in models:
        m["parts"].append("floor")
    cfg = scene3d.pack(models, 1, 0, 8)
    doc = app.createDocument(1800, 1575, "Proporções", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
    assert paper.setPixelData(b"\xf9\xfd\xff\xff" * (1800 * 1575), 0, 0, 1800, 1575)
    paper.setLocked(True)
    layers.attach(doc, cfg, 74)
    doc.waitForDone()
    path = str(Path("local/Proporções.kra").resolve())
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
    panel.top.setCurrentIndex(3)
    panel.bottom.setCurrentIndex(2)
    doc.waitForDone()
    saved = layers.lookup(doc)[1]["config"]
    assert saved["scene"]["models"][1]["proportions"] == second["proportions"]
    again = PoseEditor(saved)
    again.resize(1180, 850)
    again.pages.setCurrentIndex(1)
    again.measure_section.click()
    assert again.measures["head"][0].value() == 158
    shot(again, "proporcoes-roupa")
    again.switch_model(0)
    assert all(bar.value() == 100 for bar, field in again.measures.values())
    again.reject()
    panel._doc = lambda: None
    doc.setModified(False)
    doc.close()
    log("PASS proporções no KRA, reabertura e troca de roupa")
