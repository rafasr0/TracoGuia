"""Trajetórias da caneta em torno do piso e persistência dos quatro apoios."""
from math import dist
from pathlib import Path
import runpy

from PyQt5.QtCore import QEvent, QPointF, Qt
from tracoguia import anatomy, body3d, floor3d, guides, layers, rig3d
from tracoguia.editor import PoseEditor
from tracoguia.panel import new_document
from tracoguia.space3d import Transform

gestures = runpy.run_path(str(Path(__file__).with_name("feet.py")))
tablet, circle = gestures["tablet"], gestures["circle"]
SIDES = ("l_", "r_")


def toward(board, key, target, steps=24):
    board.select(key)
    start = board.dot(key)
    x, y, _ = board.camera().project(target)
    scale, ox, oy = board.transform()
    end = QPointF(x*scale + ox, y*scale + oy)
    tablet(board, QEvent.TabletPress, start)
    for i in range(1, steps+1):
        tablet(board, QEvent.TabletMove, start + (end-start)*(i/steps))
        assert board.active == key and rig3d.valid(board.points)
    tablet(board, QEvent.TabletRelease, end)


def on_floor(board):
    p, floor = board.points, board.floor_level
    for part in body3d.build(p):
        bottom = max(v[1] for row in part["rings"] for v in row)
        name = part["name"]
        assert bottom - floor < .01, (name, bottom, floor)
        if name.endswith(("_foot", "_hand")):
            assert abs(bottom - floor) < .02, (name, bottom, floor)
    for s in SIDES:
        assert abs(body3d.leg_bottom(p, s, (0,0,0), 1.) - floor) < .02
        assert p[s+"foot"][2] < p[s+"ankle"][2] - 35.


def by_hand(e, shot):
    b = e.board
    for joint, amount in (("waist", 65), ("chest", 166)):
        # Comece de pé sem carregar nenhuma das poses de joelhos.
        e.load_pose(1)
        e.view_preset(3)
        toward(b, "pelvis", (300., 635., 190.), 30)
        e.ground_btn.click()
        knees = b.points.copy()
        toward(b, joint, body3d.offset(knees[joint], body3d.Y, amount))
        assert b.points["chest"][1] > knees["pelvis"][1] - 20.
        assert all(knees[k] == b.points[k] for k in rig3d._LEGS)
        e.palms_btn.click()
        on_floor(b)
        assert b.pin_hands == SIDES and b.table is None
        # Arraste também os pulsos individualmente, em ângulos diferentes.
        for yaw, pitch in ((90, 0), (62, 15), (-75, 5)):
            e.load_pose(e.presets.findText("De joelhos"))
            e.set_camera(yaw, pitch)
            delta = (0., -12., 63.) if joint == "waist" else (0., -28., 175.)
            toward(b, joint, body3d.add(b.points["pelvis"], delta))
            assert b.points["chest"][1] > b.points["pelvis"][1] - 44., (joint, yaw, b.contact)
            for side in SIDES:
                x = b.points[side+"wrist"][0]
                z = b.points[side+"shoulder"][2]
                toward(b, side+"wrist", (x, b.floor_level+19, z+20))
            on_floor(b)
            assert not b.pin_hands
    e.set_camera(58, 21)
    shot(e, "apoios-manuais")


def below_floor(e):
    b = e.board
    for pose, forward in ((1, 1.), (e.presets.findText("De joelhos"), -1.)):
        for side in SIDES:
            key, joint = side+"foot", side+"ankle"
            for mode in ("Realista", "Articulado"):
                for check in e.foot_checks.values():
                    check.setChecked(False)
                e.load_pose(pose)
                e.mode.setCurrentText(mode)
                e.set_camera(90, 0)
                original = b.points.copy()
                toward(b, "pelvis", body3d.offset(original["pelvis"], body3d.Y, 137.), 8)
                assert b.points[joint][1] > b.floor_level
                buried = b.points.copy()
                e.mode.setCurrentText("Realista")
                toward(b, key, body3d.add(buried[joint], (0., 85., -90.*forward)), 8)
                assert b.points == buried and b.contact.reason == "submerso"
                if mode == "Articulado":
                    for check in e.foot_checks.values():
                        check.setChecked(True)
                e.ground_btn.click()
                restored = b.points.copy()
                assert max(dist(original[k], restored[k]) for k in restored) < .01
                e.undo()
                assert b.points == buried
                e.redo()
                assert b.points == restored
                e.ground_btn.click()
                assert b.points == restored
                e.set_camera(-64 if forward < 0 else 38, 9)
                arc, step = circle(b, side, 48, 1, True, 24)
                assert 1. < arc <= 148.1 and step <= 30.1, (pose, side, mode, arc, step)
                e.ground_btn.click()
                assert forward * (b.points[key][2] - b.points[joint][2]) > 35.
                assert abs(max(floor3d.soles(b.points)) - b.floor_level) < .01
    for check in e.foot_checks.values():
        check.setChecked(True)


def shadows(b):
    p, h = b.points, b.floor_level
    parts = {part["name"] for part in body3d.build(p)}
    local = list(floor3d.shadows(p, h))
    assert {name for name, _ in local} == parts
    assert all(shade[2] > 0 and shade[3] > 0 and shade[5] > 0 for _, shade in local)
    for side in SIDES:
        hand = side+"hand"
        assert sum(k == hand for k, _ in local) > 1
        assert sum(k == hand for k, _ in floor3d.shadows(p, h+100.)) == 1
    # Mude escala e giro da figura, mantendo a mesma luz no mundo.
    t = Transform(dict(b.members()[b.index], x=510., z=-110., scale=145, turn=-48), h)
    common = list(floor3d.shadows(p, h, t))
    assert len(common) == len(local)
    for (name, shade), (other, transformed) in zip(local, common):
        assert name == other and abs(shade[5]-transformed[5]) < .001
        assert abs(shade[2]*t.scale - transformed[2]) < .001
        if shade[4] == 36:
            x, _, z = t.world((shade[0], h, shade[1]))
            assert dist((x, z), transformed[:2]) < .001


def example(e, app, shot):
    b = e.board
    e.load_pose(1)
    initial = b.points.copy()
    e.set_camera(56, 21)
    idx = e.presets.findText("Quatro apoios")
    assert idx > 0
    e.presets.activated[int].emit(idx)
    start = b.points.copy()
    assert b.realistic and b.pin_hands == b.pin_feet == SIDES
    assert (b.yaw, b.pitch) == (56, 21) and b.table is None and b.active == "chest"
    for yaw, pitch in ((90,0), (-60,30), (56,21)):
        e.set_camera(yaw, pitch)
        heights = [b.dot(k).y() for k in start]
        assert abs((min(heights)+max(heights))*.5 - b.height()*.5) < 24.
    on_floor(b)
    shadows(b)
    shot(e, "quatro-apoios")
    e.undo()
    assert b.points == initial and not b.pin_hands
    e.redo()
    assert b.points == start and b.pin_hands == SIDES
    e.ground_btn.click()
    assert b.points == start
    toward(b, "chest", body3d.offset(start["chest"], body3d.Y, 32.))
    assert b.points["chest"][1] > start["chest"][1] + 20.
    on_floor(b)
    for key in start:
        if key.endswith(("_wrist", "_hand", "_knee", "_ankle", "_foot")):
            assert b.points[key] == start[key]
        if key.endswith("_elbow"):
            assert dist(b.points[key], start[key]) > 10.
    shot(e, "quatro-apoios-baixo")
    e.undo()
    assert b.points == start
    cfg = b.config()
    cfg["parts"] = guides.BODY + ["floor"]
    path = str(Path("local/Quatro apoios.kra").resolve())
    doc = new_document()
    doc.setBatchmode(True)
    try:
        layers.attach(doc, cfg, 62)
        doc.waitForDone()
        assert doc.saveAs(path)
        doc.waitForDone()
    finally:
        doc.close()
    doc = app.openDocument(path)
    doc.waitForDone()
    try:
        config = layers.lookup(doc)[1]["config"]
        assert tuple(config["pin_hands"]) == SIDES and "floor" in config["parts"]
        loaded = PoseEditor(config)
        assert loaded.board.points == start
        on_floor(loaded.board)
        loaded.reject()
    finally:
        doc.close()


def test(app, shot, log):
    e = PoseEditor(guides.default())
    e.resize(910, 890)
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.show()
    e.mode.setCurrentText("Realista")
    e.supports.setChecked(True)
    e.grab()
    by_hand(e, shot)
    log("PASS da pose em pé aos quatro apoios, abaixando tórax ou cintura e arrastando os pulsos em três vistas")
    below_floor(e)
    log("PASS caneta sob o chão, retorno ao piso, troca de modo, histórico e retomada do giro nos dois pés")
    example(e, app, shot)
    log("PASS Quatro apoios, inclinação com mãos fixas, sombras do corpo inteiro em escala e reabertura do KRA")
    e.reject()
