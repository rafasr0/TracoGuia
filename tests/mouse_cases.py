"""Mouse no editor compacto, com e sem as ferramentas abertas."""
from copy import deepcopy
from pathlib import Path
import runpy

from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtWidgets import QApplication

from tracoguia import guides, i18n, rig3d
from tracoguia.editor import PoseEditor


mouse = runpy.run_path(str(Path(__file__).with_name("pin_click.py")))
send, right_click = mouse["send"], mouse["right_click"]


def drag(board, start, delta):
    send(board, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    for fraction in (.5, 1.0):
        send(board, QEvent.MouseMove, start + delta * fraction, Qt.NoButton, Qt.LeftButton)
    send(board, QEvent.MouseButtonRelease, start + delta, Qt.LeftButton, Qt.NoButton)
    assert board.anchor is board.rotating is board.placing is None


def check(log, code):
    i18n.set_language(code)
    editor = PoseEditor(guides.default())
    editor.setAttribute(Qt.WA_DontShowOnScreen)
    editor.resize(790, 660)
    editor.set_camera(22, 7)
    editor.show()
    editor.grab()
    b = editor.board
    widths = []
    moved = 0
    assert editor.sidebar.isHidden()
    for expanded in (False, True):
        if expanded:
            editor.tools.click()
        QApplication.processEvents()
        widths.append(b.width())
        assert editor.sidebar.isVisible() == expanded
        assert editor.pin_point.isVisible() and editor.joint.isVisible()
        assert editor.views.geometry().right() < editor.undo_btn.geometry().left()
        for mode in (0, 1, 2):
            editor.mode.setCurrentIndex(mode)
            assert b.realistic == (mode == 2)
            for key in rig3d.LABELS:
                before = deepcopy(b.points)
                point = b.dot(key)
                right_click(b, point)
                assert b.pins == (key,) and editor.pin_point.isChecked(), key
                assert editor.joint.currentData() == b.active == key
                drag(b, point, QPointF(12, 11))
                assert before == b.points, ("locked", mode, key)
                right_click(b, point)
                assert not b.pins and not editor.pin_point.isChecked()
                # O piso ou o sentido da dobra pode bloquear a primeira direção.
                for dx, dy in ((-10, -12), (12, 10), (14, -8), (-9, 11)):
                    drag(b, point, QPointF(dx, dy))
                    assert b.active == key and rig3d.valid(b.points)
                    if before != b.points:
                        break
                assert before != b.points, (mode, key, expanded, b.contact)
                after = deepcopy(b.points)
                editor.undo_btn.click()
                assert b.points == before
                editor.redo_btn.click()
                assert b.points == after
                editor.undo_btn.click()
                moved += 1
                assert before == b.points
        original = deepcopy(b.points)
        old = b.yaw, b.pitch
        drag(b, QPointF(12, 15), QPointF(47, 28))
        assert old != (b.yaw, b.pitch) and b.points == original
        editor.set_camera(*old)
    assert widths[0] > widths[1] + 210
    assert moved == 21 * 3 * 2, moved
    editor.reject()
    log("PASS mouse", code, "21 pontos × 3 modos × 2 layouts, clique direito, arraste, câmera, histórico", moved)


def test(log):
    original = i18n.current()
    try:
        check(log, "en")
        check(log, "pt_BR")
    finally:
        i18n.set_language(original)
