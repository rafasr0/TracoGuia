"""Colisões pelo caminho real do editor, com uma mesa digitalizadora simulada."""
from copy import deepcopy
from math import dist
from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QKeyEvent, QTabletEvent
from tracoguia import anatomy, collision, floor3d, guides, rig3d
from tracoguia.editor import PoseEditor


def tablet(board, kind, pos):
    board.tabletEvent(QTabletEvent(kind, pos, pos, QTabletEvent.Stylus, QTabletEvent.Pen,
                                  .64, 0, 0, 0., 0., 0, Qt.NoModifier, 42, Qt.LeftButton, Qt.LeftButton))


def test(shot, log):
    editor = PoseEditor(guides.default())
    editor.resize(900, 880)
    editor.adjust.click()
    editor.ensurePolished()
    editor.grab()
    b = editor.board
    assert b.protect and editor.collision_check.isChecked() and editor.collision_check.isEnabled()
    p = deepcopy(b.points)
    start = b.dot("r_wrist")
    near = start + QPointF(-170, -132)
    far = start + QPointF(-298, -168)
    tablet(b, QEvent.TabletPress, start)
    assert b.active == "r_wrist"
    tablet(b, QEvent.TabletMove, far)
    assert b.contact and b.contact_point and "Contato" in editor.help.text()
    assert 343 < b.points["r_wrist"][0] < 420
    assert not collision.Guard(b.members(), 0).contacts(b.points)
    blocked = b.points
    tablet(b, QEvent.TabletMove, start + QPointF(34, -80))
    assert not b.contact and b.points["r_wrist"][0] > blocked["r_wrist"][0]
    tablet(b, QEvent.TabletMove, near)
    tablet(b, QEvent.TabletRelease, near)
    assert b.contact and not collision.Guard(b.members(), 0).contacts(b.points)
    shot(editor, "contato")
    stopped = deepcopy(b.points)
    assert len(editor.previous) == 1
    editor.undo()
    assert b.points == p and not b.contact
    editor.redo()
    assert b.points == stopped
    editor.undo()

    editor.collision_check.click()
    assert not b.protect
    start = b.dot("r_wrist")
    b.press(start)
    b.drag(start + QPointF(-140, -135))
    b.release()
    assert not b.contact and collision.Guard(b.members(), 0).contacts(b.points)
    editor.undo()
    editor.collision_check.click()
    editor.mode.setCurrentIndex(1)
    assert not editor.collision_check.isEnabled()
    editor.mode.setCurrentIndex(0)
    assert b.protect and editor.collision_check.isEnabled()

    b.select("r_wrist")
    editor.z.setValue(212)
    assert b.points["r_wrist"][2] > 100
    editor.undo()
    assert b.points == p
    for _ in range(18):
        b.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Left, Qt.ShiftModifier))
    assert b.contact and b.points["r_wrist"][0] > 350
    assert abs(dist(b.points["r_wrist"], b.points["r_elbow"]) -
               dist(p["r_wrist"], p["r_elbow"])) < 1e-6
    editor.reject()
    log("PASS caneta simulada, contato, recuo, histórico, controle de colisão, setas e modo Livre")

    editor = PoseEditor(guides.default())
    b = editor.board
    editor.add_model()
    old = deepcopy(b.members())
    assert b.index == 1
    editor.positions["x"][0].setValue(-710)
    assert b.contact and b.contact[1] == 0 and "Manequim 1" in editor.help.text()
    assert b.members()[0] == old[0] and 200 < b.members()[1]["x"] < old[1]["x"]
    editor.undo()
    assert b.members() == old and not b.contact
    editor.positions["z"][0].setValue(-360)
    editor.positions["x"][0].setValue(-710)
    assert b.members()[1]["x"] == -710 and not b.contact
    editor.reject()
    log("PASS movimento de figuras em profundidades iguais e diferentes, colisão e histórico")

    editor = PoseEditor(guides.default())
    editor.resize(900, 880)
    editor.adjust.click()
    b = editor.board
    original = deepcopy(b.points)
    editor.mode.setCurrentText("Realista")
    assert b.realistic and b.linked and b.protect and b.points == original
    editor.ensurePolished()
    editor.grab()
    start = b.dot("r_ankle")
    end = start + QPointF(-7, -310)
    tablet(b, QEvent.TabletPress, start)
    tablet(b, QEvent.TabletMove, end)
    tablet(b, QEvent.TabletRelease, end)
    assert isinstance(b.contact, anatomy.Limit) and b.contact.joint == "r_knee"
    assert "Joelho" in editor.help.text()
    assert not anatomy.excess(b.points)
    assert b.points != original and not editor.flip.isVisibleTo(editor)
    # A vista oblíqua separa o joelho do tornozelo na projeção.
    editor.set_camera(-48, 6)
    shot(editor, "realista")
    editor.set_camera(0, 0)
    stopped = b.points
    editor.undo()
    assert b.points == original and b.realistic
    editor.redo()
    assert b.points == stopped
    editor.undo()
    editor.collision_check.click()
    assert b.realistic and not b.protect
    b.select("head")
    start = b.dot("head")
    b.press(start)
    b.drag(start + QPointF(147, 66))
    b.release()
    assert b.contact == anatomy.Limit("head", "inclinação")
    assert not anatomy.excess(b.points)
    editor.undo()
    b.select("r_elbow")
    editor.invert()
    assert b.points == original
    editor.mode.setCurrentText("Articulado")
    editor.invert()
    bent = deepcopy(b.points)
    assert anatomy.excess(bent)
    editor.mode.setCurrentText("Realista")
    assert b.points == bent and editor.flip.text() == "Corrigir dobra" and not editor.flip.isHidden()
    editor.flip.click()
    assert not anatomy.excess(b.points)
    assert all(dist(b.points[k], original[k]) < 1.e-6 for k in original)
    editor.undo()
    assert b.points == bent
    editor.redo()
    editor.repair.click()
    assert b.realistic
    editor.reject()
    log("PASS modo Realista com caneta, limite azul, correção de dobra, histórico e colisão opcional")

    # Regressão de Pés no chão após levantar a perna no modo Realista.
    editor = PoseEditor(guides.default())
    editor.resize(910, 890)
    editor.mode.setCurrentText("Realista")
    editor.supports.setChecked(True)
    editor.ensurePolished()
    editor.grab()
    b = editor.board
    start = b.dot("r_ankle")
    end = start + QPointF(-7, -310)
    for event, pos in ((QEvent.TabletPress, start), (QEvent.TabletMove, end),
                       (QEvent.TabletRelease, end)):
        tablet(b, event, pos)
    assert b.active == "r_ankle" and b.points["r_foot"][2] < b.points["r_ankle"][2]
    lifted = deepcopy(b.points)
    editor.set_camera(62, 7)
    editor.ground_btn.click()
    planted = deepcopy(b.points)
    assert planted["r_foot"][2] > planted["r_ankle"][2]
    assert planted["l_ankle"] == lifted["l_ankle"] and planted["l_foot"] == lifted["l_foot"]
    assert not anatomy.excess(planted) and not collision.Guard(b.members(), 0).contacts(planted)
    assert all(abs(h-b.floor_level) < 1.e-5 for h in floor3d.soles(planted))
    shot(editor, "pes-no-chao")
    editor.ground_btn.click()
    assert b.points == planted
    editor.undo()
    assert b.points == lifted
    editor.redo()
    assert b.points == planted and b.realistic
    editor.undo()
    editor.pin_point.click()
    previous = len(editor.previous)
    editor.ground_btn.click()
    assert b.points == lifted and len(editor.previous) == previous
    assert "ponto fixo" in editor.help.text()
    editor.pin_point.click()
    editor.ground_btn.click()
    assert b.points == planted
    editor.reject()
    log("PASS Pés no chão no modo Realista, elevação com caneta, apoio, trava e histórico")

    # Quadril para baixo, depois as duas pontas para trás vistas de perfil.
    # Na 0.12.1 o anel azul aparecia só depois de o pé ficar ao contrário.
    editor = PoseEditor(guides.default())
    editor.resize(910, 890)
    editor.mode.setCurrentText("Realista")
    editor.supports.setChecked(True)
    editor.ensurePolished()
    editor.grab()
    b = editor.board
    for key, movement in (("pelvis", (0, 133)), ("l_foot", (217, 4)), ("r_foot", (217, 4))):
        before = deepcopy(b.points)
        start = b.dot(key)
        end = start + QPointF(*movement)
        tablet(b, QEvent.TabletPress, start)
        assert b.active == key
        tablet(b, QEvent.TabletMove, end)
        tablet(b, QEvent.TabletRelease, end)
        assert dist(before[key], b.points[key]) > 1.
        if key == "pelvis":
            assert b.points[key][1] > 530
            editor.set_camera(90, 0)
        else:
            assert b.contact == anatomy.Limit(key[:2] + "ankle", "direção")
            assert "recuar a perna" in editor.help.text()
            assert b.points[key][2] > b.points[key[:2] + "ankle"][2]
            assert all(abs(y - b.floor_level) < 1.e-5 for y in floor3d.soles(b.points))
    feet = deepcopy(b.points)
    editor.set_camera(83, 0)
    shot(editor, "limite-dos-pes")
    editor.set_camera(123, 26)
    shot(editor, "limite-obliquo")
    editor.undo()
    assert b.points == before
    editor.redo()
    assert b.points == feet
    editor.ground_btn.click()
    assert not anatomy.excess(b.points, b.floor_level, support=True)
    editor.reject()
    log("PASS agachar e arrastar os dois pés para trás sem inversão")

    # Os dois outros modos já são exercitados em runner.py. Aqui cada
    # controle precisa se mover com a caneta, inclusive com a câmera girada.
    editor = PoseEditor(guides.default())
    editor.mode.setCurrentText("Realista")
    editor.resize(910, 890)
    editor.ensurePolished()
    editor.grab()
    b = editor.board
    assert not b.limit_ankles
    assert editor.presets.findData("fours") == 7
    for strict in (True, False):
        editor.ankle_check.setChecked(strict)
        assert b.limit_ankles == strict
        for i in range(editor.presets.findData("fours")):
            editor.load_pose(i + 1)
            editor.set_camera((-36, 24, 54, -65, 17, -58, 59)[i], 14)
            base = deepcopy(b.points)
            for key in rig3d.LABELS:
                for dx, dy in ((-12, -8), (16, 9), (4, -16), (-8, 15)):
                    start = b.dot(key)
                    end = start + QPointF(dx, dy)
                    tablet(b, QEvent.TabletPress, start)
                    assert b.active == key, (i, key, b.active)
                    tablet(b, QEvent.TabletMove, end)
                    tablet(b, QEvent.TabletRelease, end)
                    q = b.points
                    assert rig3d.valid(q) and not anatomy.excess(q, limit_ankles=strict), (i, key, strict)
                    assert max(floor3d.soles(q)) <= b.floor_level + 1.e-5, (i, key)
                    if q != base:
                        editor.undo()
                        assert b.points == base and b.realistic, (i, key)
                        editor.redo()
                        assert b.points == q and b.realistic
                        editor.undo()
                        if dist(base[key], q[key]) > .5:
                            break
                else:
                    raise AssertionError(("Controle imóvel", i, key))
    editor.reject()
    log("PASS modo Realista com caneta nos 21 pontos, 7 poses, com e sem limite de tornozelo, desfazer e refazer")
