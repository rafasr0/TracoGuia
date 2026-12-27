"""Quatro vistas compartilhando a mesma pose, projeção, mouse e histórico."""
from copy import deepcopy
from pathlib import Path
import runpy
from time import monotonic

from PyQt5.QtCore import QEvent, QEventLoop, QPoint, QPointF, Qt, QTimer
from PyQt5.QtGui import QKeyEvent, QWheelEvent
from PyQt5.QtWidgets import QApplication

from tracoguia import guides, layers, rig3d
from tracoguia.editor import PoseEditor


mouse = runpy.run_path(str(Path(__file__).with_name("mouse_cases.py")))
send, drag, right_click = mouse["send"], mouse["drag"], mouse["right_click"]


def navigation(e):
    b = e.board
    original = deepcopy(b.config())
    guide = layers.render(420, 580, original)
    assert b.quad is None
    e.quad_btn.click()
    q = b.quad
    assert e.quad_btn.isChecked() and q and len(set(q.labels)) == 4
    assert q.at(b, QPointF(b.rect().center())) is None
    for pane in range(4):
        assert q.view(b, pane).camera.orthographic == bool(pane)
        focus = b.dot("r_ankle", pane=pane)
        where = q.rect(b, pane).topLeft() + QPointF(12, 13)
        event = QWheelEvent(focus, focus, QPoint(), QPoint(0, 120), Qt.NoButton,
                            Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(b, event)
        assert q.zoom[pane] > 1 and q.zoom.count(1.) == 3
        assert (focus - b.dot("r_ankle", pane=pane)).manhattanLength() < .001
        d = QPointF(7, 4)
        send(b, QEvent.MouseButtonPress, focus, Qt.MiddleButton, Qt.MiddleButton)
        send(b, QEvent.MouseMove, focus+d, Qt.NoButton, Qt.MiddleButton)
        send(b, QEvent.MouseButtonRelease, focus+d, Qt.MiddleButton, Qt.NoButton)
        assert (focus + d - b.dot("r_ankle", pane=pane)).manhattanLength() < .001
        assert b.pane == pane and b._idle()
        if pane:
            drag(b, where, d)
            assert (focus + d*2 - b.dot("r_ankle", pane=pane)).manhattanLength() < .001
        assert b.config() == original
        assert layers.render(420, 580, b.config()) == guide
        send(b, QEvent.MouseButtonDblClick, where, Qt.LeftButton, Qt.LeftButton)
        send(b, QEvent.MouseButtonRelease, where, Qt.LeftButton, Qt.NoButton)
        assert q.zoom == [1.] * 4 and q.offset == [QPointF()] * 4
    other = [b.dot("l_wrist", pane=i) for i in (1, 2, 3)]
    drag(b, QPointF(9, 11), QPointF(45, 27))
    assert (b.yaw, b.pitch) != (original["yaw"], original["pitch"])
    assert [b.dot("l_wrist", pane=i) for i in (1, 2, 3)] == other
    e.set_camera(original["yaw"], original["pitch"])
    assert b.config() == original and not e.previous
    QApplication.setActiveWindow(e)
    b.setFocus()
    QApplication.processEvents()
    for kind in (QEvent.KeyPress, QEvent.KeyRelease):
        QApplication.sendEvent(b, QKeyEvent(kind, Qt.Key_Q, Qt.NoModifier, "q"))
    assert b.quad is None and b.pane == 0 and b.config() == original
    e.quad_btn.click()


def joints(e, log):
    b = e.board
    count = 0
    for mode in (0, 1, 2):
        e.mode.setCurrentIndex(mode)
        for pane in range(4):
            for key in rig3d.LABELS:
                # Em perfil dois controles podem ocupar exatamente o mesmo pixel.
                b.select(key)
                p = b.dot(key, pane=pane)
                assert b.nearest(QPointF(round(p.x()), round(p.y()))) == key, (pane, key)
                before = deepcopy(b.points)
                right_click(b, p)
                assert b.pins == (key,) and b.pane == pane
                drag(b, p, QPointF(-8, 9))
                assert b.points == before
                right_click(b, p)
                assert not b.pins
                for dx, dy in ((-10, -12), (12, 10), (14, -8), (-9, 11)):
                    drag(b, p, QPointF(dx, dy))
                    assert b.active == key and rig3d.valid(b.points), (mode, pane, key)
                    if b.points != before:
                        break
                assert b.points != before, (mode, pane, key, b.contact)
                if mode == 1 and key == "r_hand":
                    assert (b.dot(key, pane=pane)-p-QPointF(dx, dy)).manhattanLength() < .01
                after = deepcopy(b.points)
                e.undo()
                assert b.points == before
                e.redo()
                assert b.points == after
                e.undo()
                count += 1
    assert count == 21 * 4 * 3
    log("PASS quatro vistas, mouse, travar e soltar, histórico, 21 pontos × 4 vistas × 3 modos", count)


def group(e):
    b = e.board
    e.mode.setCurrentIndex(1)
    e.add_model()
    assert b.index == 1
    first = deepcopy(b.members()[0])
    for pane, axes in enumerate(("xz", "xy", "zy", "xz")):
        # Em perfil o cotovelo cobre a cintura. No topo, cabeça e tronco coincidem.
        segment = (("chest", "waist"), ("chest", "waist"),
                   ("l_knee", "l_ankle"), ("r_elbow", "r_wrist"))[pane]
        a, c = (b.dot(k, pane=pane) for k in segment)
        where = (a+c) / 2
        assert b.nearest(where) is None and b.body_at(where) == 1, pane
        before = deepcopy(b.members()[1])
        send(b, QEvent.MouseButtonPress, where, Qt.LeftButton, Qt.LeftButton)
        for d in (QPointF(6, -8), QPointF(14, -12)):
            send(b, QEvent.MouseMove, where+d, Qt.NoButton, Qt.LeftButton)
            b.grab()
        send(b, QEvent.MouseButtonRelease, where+d, Qt.LeftButton, Qt.NoButton)
        assert b._idle() and b.index == 1 and b.members()[0] == first
        after = b.members()[1]
        assert {k for k in before if before[k] != after[k]} == set(axes), (pane, axes)
        rendered = b.grab().toImage()
        b.quad.frames = [None] * 4
        assert b.grab().toImage() == rendered
        e.undo()
        assert b.members()[1] == before
    e.switch_model(0)
    assert b.index == 0 and b.members()[0] == first


def detail(log):
    e = PoseEditor(dict(guides.default(), top=2, bottom=2))
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.resize(940, 714)
    e.set_camera(38, 10)
    e.show()
    b = e.board
    e.quad_btn.click()
    e.mode.setCurrentIndex(1)
    before = deepcopy(b.points)
    e.load_pose(7)
    b.select("r_wrist")
    at = b.dot("r_wrist", pane=2)
    b.press(at)
    b.drag(at + QPointF(-16, 13))
    assert b.figure_moving()
    draft = b.grab().toImage()
    guide = layers.render(360, 480, b.config())
    b.release()
    assert b.quad.pending == set(range(4))
    deadline = monotonic() + 5
    while b.quad.pending and monotonic() < deadline:
        loop = QEventLoop()
        QTimer.singleShot(25, loop.quit)
        loop.exec_()
    assert not b.quad.pending and not b.refine_timer.isActive()
    ready = b.grab().toImage()
    assert draft != ready and layers.render(360, 480, b.config()) == guide
    b.quad.frames = [None] * 4
    assert b.grab().toImage() == ready
    e.undo()
    e.undo()
    assert b.points == before
    for pane in range(4):
        rect = b.quad.rect(b, pane)
        assert all(rect.contains(b.dot(k, pane=pane)) for k in b.points)
    # Fechar as vistas com um redesenho pendente não deixa tarefas em segundo plano.
    b.defer_detail()
    e.quad_btn.click()
    assert b.quad is None and not b.refine_timer.isActive()
    e.reject()
    log("PASS detalhe após arraste, guia idêntica, desfazer de quatro apoios para em pé")


def large_preview(log):
    # A prévia temporária usa menos pixels em 4K. Cada ponto projetado precisa
    # coincidir com os volumes pintados, mesmo no canto inferior direito.
    e = PoseEditor(guides.default())
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.resize(2880, 1620)
    e.set_camera(36, 12)
    e.show()
    e.mode.setCurrentIndex(1)
    e.quad_btn.click()
    e.floor.setChecked(False)
    b = e.board
    b.select("r_wrist")
    at = b.dot("r_wrist")
    b.press(at)
    b.drag(at + QPointF(-8, -10))
    b.grab()
    for pane, (_, pixmap) in enumerate(b.quad.frames):
        rect = b.quad.rect(b, pane)
        image = pixmap.toImage()
        assert 0 < image.width() < rect.width()
        for name in ("head", "pelvis", "l_knee", "r_knee", "r_wrist"):
            where = b.dot(name, pane=pane) - rect.topLeft()
            x = round(where.x() * image.width() / rect.width())
            y = round(where.y() * image.height() / rect.height())
            assert image.valid(x, y) and image.pixelColor(x, y).alpha(), (pane, name, x, y)
    b.release()
    e.quad_btn.click()
    e.reject()
    log("PASS prévia em resolução reduzida alinhada aos controles nas quatro vistas")


def test(log):
    editor = PoseEditor(guides.default())
    editor.setAttribute(Qt.WA_DontShowOnScreen)
    editor.resize(916, 722)
    editor.set_camera(36, 12)
    editor.show()
    editor.grab()
    try:
        navigation(editor)
        joints(editor, log)
        group(editor)
        log("PASS quatro ângulos, zoom, deslocamento, reenquadrar, cena com dois corpos e guia inalterada")
    finally:
        editor.reject()
    detail(log)
    large_preview(log)
