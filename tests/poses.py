"""Uma pose por arquivo, prévia e aplicação entre cenas e corpos diferentes."""
import json
from copy import deepcopy
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PyQt5.QtCore import QTimer
from tracoguia import anatomy, collision, guides, layers, posture, rig3d, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.library import Library, PoseLibrary
from tracoguia.shelf import PoseDialog


def interact(editor, action):
    issues = []

    def click():
        pane = None
        try:
            pane = next(d for d in editor.findChildren(PoseDialog) if d.isVisible())
            action(pane)
        except Exception as exc:
            issues.append(exc)
        finally:
            if pane is not None and pane.isVisible():
                pane.reject()

    QTimer.singleShot(65, click)
    editor.poses_btn.click()
    if issues:
        raise issues[0]


def reopen_example(app, title, w, h, cfg):
    doc = app.createDocument(w, h, title, "RGBA", "U8", "", 144.0)
    doc.setBatchmode(True)
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
    assert paper.setPixelData(b"\xf9\xfd\xff\xff" * (w * h), 0, 0, w, h)
    paper.setLocked(True)
    layers.attach(doc, cfg, 74)
    doc.waitForDone()
    path = str(Path("local", title + ".kra").resolve())
    assert doc.saveAs(path)
    doc.waitForDone()
    doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    return doc


def test(app, shot, log):
    check = TestCase()
    with TemporaryDirectory(dir="local") as tmp:
        folder = Path(tmp) / "Poses"
        assert PoseLibrary().folder != Library().folder
        a = PoseEditor(dict(guides.default(), top=2, bottom=2))
        a.pose_library = PoseLibrary(folder)
        a.measures["upper_arm"][0].setValue(114)
        a.measures["head"][0].setValue(135)
        a.positions["scale"][0].setValue(81)
        a.positions["turn"][0].setValue(-40)
        a.load_pose(5)
        a.board.select("r_elbow")
        a.pin_point.click()
        source = deepcopy(a.board.members()[0])
        name = "Aceno de boas-vindas"

        def save(pane):
            assert pane.collections.currentIndex() == 1 and pane.entries.count() == 6
            pane.collections.setCurrentIndex(0)
            assert not pane.apply_btn.isEnabled() and not pane.entries.count()
            pane.name_box.setText(name)
            pane.save_btn.click()
            assert pane.entries.count() == 1

        interact(a, save)
        assert a.board.members()[0] == source
        a.reject()
        store = PoseLibrary(folder)
        ((key, record),) = store.items()
        entry = json.loads((folder / (key + ".json")).read_text(encoding="utf-8"))
        assert entry["format"] == "tracoguia.pose" and entry["pose"] == record
        assert set(record) == {"name", "gesture"} and record["name"] == name
        assert set(record["gesture"]) == {"bones", "chest", "hips", "both_feet"}
        assert posture.valid(record["gesture"])
        with check.assertRaises(ValueError):
            store.save(name.upper(), source)
        with check.assertRaises(ValueError):
            Library(folder).remove(key)
        damaged = folder / ("a"*32 + ".json")
        entry["pose"]["gesture"]["bones"]["head"] = [0, 0, 0]
        damaged.write_text(json.dumps(entry), encoding="utf-8")
        assert store.items() == [(key, record)] and store.skipped == 1
        with check.assertRaises(ValueError):
            store.remove(damaged.stem)
        damaged.unlink()
        for label, i in (("Corrida", 2), ("Em repouso", 3), ("Passo à frente", 1)):
            store.save(label, dict(source, points=rig3d.preset(i)))
        assert len(store.items()) == 4 and not store.skipped

        editor = PoseEditor(guides.default())
        editor.pose_library = PoseLibrary(folder)
        editor.resize(1180, 840)
        editor.set_camera(8, 7)
        b = editor.board
        editor.positions["x"][0].setValue(-424)
        editor.positions["turn"][0].setValue(17)
        editor.measures["head"][0].setValue(144)
        editor.measures["forearm"][0].setValue(85)
        editor.measures["thigh"][0].setValue(88)
        editor.positions["scale"][0].setValue(88)
        editor.base_box.setCurrentIndex(2)
        b.select("r_elbow")
        editor.pin_point.click()

        def conflict(pane):
            assert not pane.apply_btn.isEnabled() and "fixo" in pane.message.text()

        interact(editor, conflict)
        editor.clear_pins.click()

        def preview(pane):
            assert pane.entries.count() == 4
            assert pane.entries.currentItem().text() == name
            assert pane.apply_btn.isEnabled()
            old = pane.preview.pixmap().toImage()
            pane.view.setCurrentIndex(2)
            assert pane.preview.pixmap().toImage() != old
            pane.view.setCurrentIndex(0)
            shot(pane, "minhas-poses")
            pane.apply_btn.click()

        def use_pose(pane):
            assert pane.apply_btn.isEnabled()
            pane.apply_btn.click()

        for i in range(3):
            if i:
                editor.add_model()
                editor.positions["x"][0].setValue((i-1)*448)
                if i == 2:
                    editor.positions["turn"][0].setValue(-10)
                    editor.base_box.setCurrentIndex(1)
                    editor.positions["muscle"][0].setValue(60)
                    for measure, value in (("head", 90), ("shoulders", 122), ("forearm", 110),
                                           ("thigh", 109), ("arm_width", 114)):
                        editor.measures[measure][0].setValue(value)
            before = deepcopy(b.members())
            interact(editor, preview if i == 0 else use_pose)
            after = deepcopy(b.members())
            assert b.index == i and before[:i] == after[:i]
            expected, level = posture.transfer(record["gesture"], before[i])
            assert b.points == expected and b.floor_level == level and b.points != before[i]["points"]
            assert after[i] == dict(before[i], points=expected, floor_level=level)
            assert (b.yaw, b.pitch) == (8, 7)
            assert dist(expected["r_elbow"], source["points"]["r_elbow"]) > 1
            editor.undo()
            assert b.members() == before
            editor.redo()
            assert b.members() == after
        editor.switch_model(1)
        b.select("r_wrist")
        shot(editor, "poses-compartilhadas")
        cfg = deepcopy(b.config())
        assert guides.valid(cfg)
        editor.reject()
        # O mesmo gesto cruzado pode caber no tórax de origem e atravessar
        # uma figura mais larga. A prévia deve permitir comparar as opções.
        crossing = PoseEditor(guides.default())
        board = crossing.board
        for joint, dest in (("l_wrist", (332, 321, 103)), ("l_hand", (383, 307, 80)),
                            ("r_wrist", (405, 275, 180)), ("r_wrist", (277, 223, 167)),
                            ("r_hand", (225, 229, 140)), ("r_wrist", (275, 260, 136))):
            board.select(joint)
            board.points = board.solve(board.points, dest)
            assert not board.contact
        store.save("Braços cruzados", board.members()[0])
        crossing.reject()
        broad = PoseEditor(guides.default())
        broad.pose_library = store
        broad.positions["fat"][0].setValue(40)
        broad.positions["muscle"][0].setValue(20)
        guard = collision.Guard(broad.board.members(), 0)

        def compare(pane):
            pane.entries.setCurrentRow(1)
            assert pane.entries.currentItem().text() == "Braços cruzados"
            assert pane.adapt.isVisible() and pane.adapt.isChecked()
            assert not guard.contacts(pane.selection[0])
            shot(pane, "ajustar-bracos")
            pane.adapt.click()
            assert guard.contacts(pane.selection[0]) and "sobreposição" in pane.message.text()
            pane.adapt.click()
            pane.apply_btn.click()

        interact(broad, compare)
        assert not guard.contacts(broad.board.points)
        assert broad.board.points["l_wrist"][0] > broad.board.points["r_wrist"][0]
        broad.resize(884, 852)
        shot(broad, "bracos-cruzados")
        crossed = deepcopy(broad.board.config())
        broad.reject()
        doc = reopen_example(app, "Braços cruzados", 1350, 1890, crossed)
        reopened = PoseEditor(layers.lookup(doc)[1]["config"])
        assert reopened.board.points == crossed["points"]
        assert not guard.contacts(reopened.board.points)
        reopened.mode.setCurrentText("Realista")
        assert not anatomy.excess(reopened.board.points)
        reopened.board.select("l_elbow")
        assert reopened.flip.isHidden()
        reopened.reject()
        doc.close()
        log("PASS transferência de braços cruzados, ajuste sugerido, comparação e aplicação em outro corpo")
        store.remove(key)
        assert len(PoseLibrary(folder).items()) == 4
    log("PASS poses independentes, Unicode, isolamento, duplicatas, prévia, travas, 3 corpos e histórico")

    models = cfg["scene"]["models"]
    for m in models:
        if "floor" not in m["parts"]:
            m["parts"].append("floor")
    cfg = scene3d.pack(models, 1, 8, 7)
    doc = reopen_example(app, "Poses compartilhadas", 1800, 1575, cfg)
    again = PoseEditor(layers.lookup(doc)[1]["config"])
    for i in range(3):
        again.switch_model(i)
        assert again.board.points == models[i]["points"]
        assert again.board.models[i].get("proportions") == models[i].get("proportions")
    again.reject()
    doc.close()
    log("PASS KRA com pose compartilhada preserva os 3 corpos após excluir a pose da biblioteca")
