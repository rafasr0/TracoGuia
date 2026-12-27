"""Biblioteca entre cenas, pinos individuais, atalhos e reabertura de KRA."""
from copy import deepcopy
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory

from PyQt5.QtCore import QEvent, QPointF, QTimer, Qt
from PyQt5.QtGui import QKeyEvent, QTabletEvent
from tracoguia import guides, layers, rig3d, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.library import Library
from tracoguia.shelf import LibraryDialog
from tracoguia.panel import StudyDock


def test(app, shot, log):
    with TemporaryDirectory(dir="local") as folder:
        first = PoseEditor(dict(guides.default(), top=2, bottom=2))
        first.resize(960, 830)
        first.library = Library(Path(folder))
        first.positions["scale"][0].setValue(89)
        first.positions["muscle"][0].setValue(34)
        first.base_box.setCurrentIndex(2)
        first.measures["head"][0].setValue(125)
        first.measures["waist"][0].setValue(78)
        first.measures["forearm"][0].setValue(120)
        first.load_pose(5)
        first.positions["turn"][0].setValue(42)
        b = first.board
        b.select("l_elbow")
        first.pin_point.click()
        saved = deepcopy(b.members()[0])
        assert "l_elbow" in saved["pins"]
        name = "Lia"
        issues = []

        def interact(editor, action):
            def click():
                pane = next(d for d in editor.findChildren(LibraryDialog) if d.isVisible())
                try:
                    action(pane)
                except Exception as exc:
                    issues.append(exc)
                finally:
                    if pane.isVisible():
                        pane.reject()
            QTimer.singleShot(70, click)
            editor.library_btn.click()
            if issues:
                raise issues[0]

        def save(pane):
            assert not pane.add_btn.isEnabled()
            pane.name_box.setText(name)
            pane.save_btn.click()
            assert pane.entries.count() == 1 and pane.add_btn.isEnabled()
            pane.reuse_pose.setChecked(True)
            shot(pane, "biblioteca")
        interact(first, save)
        assert b.members()[0] == saved
        first.reject()

        editor = PoseEditor(guides.default())
        editor.library = Library(Path(folder))
        editor.resize(1110, 830)
        board = editor.board
        plain = deepcopy(board.members()[0])
        interact(editor, lambda d: d.add_btn.click())
        assert board.index == 1 and len(board.models) == 2
        assert board.members()[0] == plain
        placed = board.members()[1]
        assert placed["points"] != saved["points"] and placed["turn"] == 0 and not board.pins
        for key in ("scale", "muscle", "top", "bottom", "proportions", "base"):
            assert placed[key] == saved[key], key
        assert placed["name"] == name
        editor.undo()
        assert board.members() == [plain]
        editor.redo()
        assert board.members()[1] == placed
        editor.switch_model(0)
        editor.positions["turn"][0].setValue(-12)

        def replace(pane):
            pane.reuse_pose.setChecked(True)
            pane.replace_btn.click()
        interact(editor, replace)
        assert board.index == 0 and len(board.models) == 2
        assert board.points == saved["points"] and board.members()[0]["turn"] == -12
        assert board.models[0]["name"] != board.models[1]["name"]
        assert board.members()[1] == placed and not board.pins
        editor.reject()
        log("PASS guardar, reabrir em outra cena, adicionar em pé, substituir com pose, nomes e histórico")

    # Uma trava sozinha não muda os pixels nem o enquadramento da construção.
    editor = PoseEditor(guides.default())
    editor.resize(900, 825)
    b = editor.board
    cfg = b.config()
    b.select("r_elbow")
    editor.pin_point.click()
    assert editor.pin_point.isChecked() and set(b.pins) == {"r_elbow"}
    assert guides.valid(b.config())
    assert layers.render(600, 840, b.config()) == layers.render(600, 840, cfg)
    for bad in (["leg"], ["l_elbow", "l_elbow"], [None], "r_wrist", {}):
        malformed = deepcopy(b.config())
        malformed["scene"]["models"][0]["pins"] = bad
        assert not guides.valid(malformed)
    before = deepcopy(b.points)
    start = b.dot("r_elbow")
    b.press(start)
    b.drag(start + QPointF(45, 25))
    b.release()
    assert b.points == before
    b.select("r_wrist")
    assert not editor.pin_point.isChecked()
    start = b.dot("r_wrist")
    for event, pos in ((QEvent.TabletPress, start), (QEvent.TabletMove, start + QPointF(82, -56)),
                       (QEvent.TabletRelease, start + QPointF(82, -56))):
        b.tabletEvent(QTabletEvent(event, pos, pos, QTabletEvent.Stylus, QTabletEvent.Pen,
                                  .65, 0, 0, 0., 0., 0, Qt.NoModifier, 42, Qt.LeftButton, Qt.LeftButton))
    assert b.points["r_elbow"] == before["r_elbow"]
    assert dist(b.points["r_wrist"], before["r_wrist"]) > 20
    assert dist(b.points["r_hand"], before["r_hand"]) > 20
    assert abs(dist(b.points["r_wrist"], b.points["r_elbow"]) -
               dist(before["r_wrist"], before["r_elbow"])) < 1e-6
    shot(editor, "cotovelo-fixo")
    example = b.config()
    editor.undo()
    assert b.points == before and "r_elbow" in b.pins
    editor.redo()
    moved = deepcopy(b.points)
    b.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Down, Qt.ShiftModifier))
    assert b.points["r_elbow"] == before["r_elbow"] and b.points["r_wrist"] != moved["r_wrist"]
    editor.undo()
    editor.z.setValue(round(b.points["r_wrist"][2]) + 36)
    assert b.points["r_elbow"] == before["r_elbow"] and b.points["r_wrist"] != moved["r_wrist"]
    editor.undo()
    editor.invert()
    assert b.points == moved
    editor.load_pose(2)
    assert b.points == moved
    editor.measures["upper_arm"][0].setValue(130)
    assert b.points == moved and editor.measures["upper_arm"][0].value() == 100
    b.select("l_knee")
    editor.pin_point.click()
    assert set(b.pins) == {"r_elbow", "l_knee"}
    editor.add_model()
    assert not b.pins
    editor.switch_model(0)
    assert set(b.pins) == {"r_elbow", "l_knee"}
    editor.clear_pins.click()
    assert not b.pins
    editor.undo()
    assert set(b.pins) == {"r_elbow", "l_knee"}
    cfg = b.config()
    editor.reject()
    log("PASS pulso em arco com cotovelo parado, pinos por figura, travas múltiplas e histórico")

    doc = app.createDocument(1350, 1890, "Cotovelo fixo", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
    assert paper.setPixelData(b"\xf9\xfd\xff\xff" * (1350 * 1890), 0, 0, 1350, 1890)
    paper.setLocked(True)
    layers.attach(doc, example, 74)
    doc.waitForDone()
    path = str(Path("local/Cotovelo fixo.kra").resolve())
    assert doc.saveAs(path)
    doc.waitForDone()
    doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    single = PoseEditor(layers.lookup(doc)[1]["config"])
    assert single.board.pins == ("r_elbow",) and single.board.points == moved
    single.reject()
    doc.close()
    log("PASS cotovelo fixo com caneta simulada, setas e profundidade, exemplo individual no KRA")

    doc = app.createDocument(740, 680, "Pontos fixos", "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    layers.attach(doc, cfg, 70)
    doc.waitForDone()
    path = str(Path("local/travas.kra").resolve())
    assert doc.saveAs(path)
    doc.waitForDone()
    doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    panel = StudyDock()
    panel._doc = lambda: doc
    panel._first_study = False
    panel._sync()
    panel.top.setCurrentIndex(2)
    doc.waitForDone()
    again = PoseEditor(layers.lookup(doc)[1]["config"])
    assert set(again.board.pins) == {"r_elbow", "l_knee"}
    again.switch_model(1)
    assert not again.board.pins
    again.reject()
    panel._doc = lambda: None
    doc.setModified(False)
    doc.close()
    log("PASS pinos no KRA e troca de roupa sem perder as travas")
