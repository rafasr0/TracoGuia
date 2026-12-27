"""Gestos completos na tela do Krita, incluindo o caminho entre as pontas."""
from math import atan2, cos, degrees, dist, pi, sin
from pathlib import Path
import runpy

from PyQt5.QtCore import QEvent, QPointF, Qt
from tracoguia import anatomy, body3d, floor3d, guides, layers, rig3d
from tracoguia.editor import PoseEditor
from tracoguia.panel import new_document

tablet = runpy.run_path(str(Path(__file__).with_name("contacts.py")))["tablet"]


def circle(b, side, radius, direction, repeat=False, steps=48):
    key, joint = side + "foot", side + "ankle"
    b.select(key)
    start, center = b.dot(key), b.dot(joint)
    initial = b.points.copy()
    length = dist(initial[joint], initial[key])
    forward = 1 if initial[key][2] > initial[joint][2] else -1
    offset = start - center
    angle = last = atan2(offset.y(), offset.x())
    arc = low = high = jump = 0.
    tablet(b, QEvent.TabletPress, start)
    tablet(b, QEvent.TabletMove, start)
    assert b.points == initial
    for i in range(1, steps+1):
        turn = angle + direction * i * 2*pi / steps
        pos = center + QPointF(radius*cos(turn), radius*sin(turn))
        tablet(b, QEvent.TabletMove, pos)
        assert b.active == key
        assert all(b.points[k] == initial[k] for k in initial if k != key)
        assert abs(dist(b.points[joint], b.points[key]) - length) < 1.e-5
        assert forward * (b.points[key][2] - b.points[joint][2]) > 0., (i, key)
        assert max(floor3d.soles(b.points)) <= b.floor_level + 1.e-5
        if repeat and i % 3 == 0 and i != steps:
            tablet(b, QEvent.TabletRelease, pos)
            tablet(b, QEvent.TabletPress, b.dot(key))
        delta = b.dot(key) - b.dot(joint)
        current = atan2(delta.y(), delta.x())
        change = degrees((current - last + pi) % (2*pi) - pi)
        arc += change
        low, high = min(low, arc), max(high, arc)
        jump = max(jump, abs(change))
        last = current
    tablet(b, QEvent.TabletRelease, pos)
    return high - low, jump


def toward(b, target):
    b.select("pelvis")
    start = b.dot("pelvis")
    x, y, _ = b.camera().project(target)
    scale, ox, oy = b.transform()
    end = QPointF(x*scale + ox, y*scale + oy)
    tablet(b, QEvent.TabletPress, start)
    for i in range(1, 31):
        tablet(b, QEvent.TabletMove, start + (end-start)*(i/30))
    tablet(b, QEvent.TabletRelease, end)
    assert b.active == "pelvis"


def manual(e):
    b = e.board
    e.load_pose(1)
    e.view_preset(3)
    before = b.points.copy()
    toward(b, (300, 635, 190))
    bent = b.points.copy()
    assert b.contact.reason == "piso" and b.contact.joint.endswith("knee")
    for side in ("l_", "r_"):
        assert all(before[side+k] == bent[side+k] for k in ("ankle", "foot"))
        assert abs(body3d.leg_bottom(bent, side, (0, 0, 0), 1.) - b.floor_level) < .04
    e.ground_btn.click()
    folded = b.points.copy()
    assert not anatomy.excess(folded, b.floor_level, support=True)
    for side in ("l_", "r_"):
        assert dist(folded[side+"knee"], bent[side+"knee"]) < .01
        assert folded[side+"foot"][2] < folded[side+"ankle"][2] - 60.
    e.undo()
    assert b.points == bent
    e.redo()
    assert b.points == folded
    toward(b, (300, 390, 0))
    assert b.contact.reason == "apoio"
    e.ground_btn.click()
    toward(b, before["pelvis"])
    assert dist(b.points["pelvis"], before["pelvis"]) < 5.
    for side in ("l_", "r_"):
        assert b.points[side+"foot"][2] > b.points[side+"ankle"][2] + 40.


def example(e, shot):
    b = e.board
    b.select("pelvis")
    e.set_camera(-64, 9)
    e.load_pose(1)
    original = b.points.copy()
    idx = e.presets.findText("De joelhos")
    assert idx > 0
    e.presets.activated[int].emit(idx)
    folded = b.points.copy()
    assert b.realistic and (b.yaw, b.pitch) == (-64, 9)
    assert all(anatomy.kneeling(folded, s, b.floor_level) for s in ("r_", "l_"))
    shot(e, "joelhos")
    e.ground_btn.click()
    assert b.points == folded
    e.undo()
    assert b.points == original
    e.redo()
    assert b.points == folded
    cfg = b.config()
    cfg["parts"] = guides.BODY + ["floor"]
    doc = new_document()
    doc.setBatchmode(True)
    try:
        layers.attach(doc, cfg, 62)
        doc.waitForDone()
        assert doc.saveAs(str(Path("local/De joelhos.kra").resolve()))
        doc.waitForDone()
    finally:
        doc.close()


def test(shot, log):
    e = PoseEditor(guides.default())
    e.resize(910, 890)
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.show()
    e.mode.setCurrentText("Realista")
    e.grab()
    b = e.board
    assert b.realistic and not b.limit_ankles
    manual(e)
    log("PASS ajoelhar de perfil, recolher os pés, desfazer, refazer e voltar a ficar em pé")
    example(e, shot)
    log("PASS De joelhos em 3D, câmera e histórico preservados, exemplo KRA")
    # Inclua o caso quase de ponta, quando os controles se sobrepõem.
    knee = e.presets.findText("De joelhos")
    cases = ((1, 0, 0), (1, 90, 0), (1, 30, 20), (1, 0, 70), (1, -145, 15),
             (3, 45, -30), (knee, 5, 15), (knee, -64, 9))
    worst = step = 0.
    for side, sign in (("l_", -1), ("r_", 1)):
        for pose, yaw, pitch in cases:
            for repeat in (False, True):
                e.load_pose(pose)
                e.set_camera(sign*yaw, pitch)
                full, jump = circle(b, side, 25 if repeat else 65, -sign if repeat else sign, repeat)
                assert 2. < full <= 148.1 and jump <= 30.1, (side, pose, yaw, pitch, repeat, full, jump)
                worst, step = max(full, worst), max(jump, step)
    log("PASS arcos de caneta contínuos e com retomadas, amplitude máx. %.1f°, passo máx. %.1f°" % (worst, step))
    e.load_pose(1)
    first = b.points.copy()
    e.add_model(True)
    e.load_pose(knee)
    e.set_camera(-42, 20)
    full, jump = circle(b, "l_", 32, 1, True)
    assert 2. < full <= 148.1 and jump <= 30.1
    assert b.index == 1 and b.members()[0]["points"] == first
    e.reject()
    log("PASS pose de joelhos e giro em cena compartilhada sem alterar a primeira figura")
