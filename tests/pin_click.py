"""Clique direito no manequim com mouse e botão lateral da caneta."""
from copy import deepcopy

from PyQt5.QtCore import QEvent, QPointF, Qt
from PyQt5.QtGui import QMouseEvent, QTabletEvent
from PyQt5.QtWidgets import QApplication

from tracoguia import guides
from tracoguia.editor import PoseEditor


def send(board, kind, pos, button, buttons):
    if kind in (QEvent.TabletPress, QEvent.TabletMove, QEvent.TabletRelease):
        event = QTabletEvent(kind, pos, pos, QTabletEvent.Stylus, QTabletEvent.Pen,
                             0., 0, 0, 0., 0., 0, Qt.NoModifier, 42, button, buttons)
    else:
        event = QMouseEvent(kind, pos, button, buttons, Qt.NoModifier)
    QApplication.sendEvent(board, event)


def right_click(board, pos, pen=False):
    press, move, release = ((QEvent.TabletPress, QEvent.TabletMove, QEvent.TabletRelease)
                            if pen else (QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.MouseButtonRelease))
    send(board, press, pos, Qt.RightButton, Qt.RightButton)
    # Uma oscilação da caneta com o botão pressionado não arrasta a junta.
    end = pos + QPointF(15, -19)
    send(board, move, end, Qt.NoButton, Qt.RightButton)
    send(board, release, end, Qt.RightButton, Qt.NoButton)


def test(shot, log):
    e = PoseEditor(guides.default())
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.resize(880, 780)
    e.set_camera(19, 7)
    e.show()
    e.grab()
    b = e.board
    original = deepcopy(b.config())
    for mode in range(e.mode.count()):
        e.mode.setCurrentIndex(mode)
        for key in b.points:
            pos = b.dot(key)
            right_click(b, pos)
            assert b.active == key and b.pins == (key,), (mode, key, b.pins)
            assert e.joint.currentData() == key and e.pin_point.isChecked()
            assert b.anchor is b.rotating is b.placing is None
            right_click(b, pos, pen=True)
            assert not b.pins and not e.pin_point.isChecked()
            assert b.config() == original
    log("PASS clique direito e caneta nos 21 pontos em três modos sem deslocar a pose")
    e.reject()

    e = PoseEditor(original)
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.resize(880, 780)
    e.tools.click()
    e.show()
    e.grab()
    b = e.board
    e.foot_checks["r_"].click()
    e.hand_checks["l_"].click()
    before = deepcopy(b.config())
    count = len(e.previous)
    pos = b.dot("r_elbow")
    right_click(b, pos, pen=True)
    # Alguns drivers também enviam o mesmo clique como mouse sintetizado.
    for kind, buttons in ((QEvent.MouseButtonPress, Qt.RightButton),
                          (QEvent.MouseButtonRelease, Qt.NoButton)):
        event = QMouseEvent(kind, pos, pos, pos, Qt.RightButton, buttons, Qt.NoModifier,
                            Qt.MouseEventSynthesizedBySystem)
        QApplication.sendEvent(b, event)
    assert b.pins == ("r_elbow",) and e.clear_pins.isVisible()
    assert len(e.previous) == count + 1
    shot(e, "clique-direito")
    e.undo()
    assert b.config() == before and not e.pin_point.isChecked()
    e.redo()
    assert b.pins == ("r_elbow",) and e.pin_point.isChecked()
    # O segundo clique real pode ser entregue como duplo clique pelo Qt.
    right_click(b, pos)
    assert not b.pins
    send(b, QEvent.MouseButtonDblClick, pos, Qt.RightButton, Qt.RightButton)
    send(b, QEvent.MouseButtonRelease, pos, Qt.RightButton, Qt.NoButton)
    assert b.pins == ("r_elbow",) and len(e.previous) == count + 3
    wrist = b.dot("r_wrist")
    target = wrist + QPointF(82, -56)
    send(b, QEvent.MouseButtonPress, wrist, Qt.LeftButton, Qt.LeftButton)
    send(b, QEvent.MouseMove, target, Qt.NoButton, Qt.LeftButton)
    send(b, QEvent.MouseButtonRelease, target, Qt.LeftButton, Qt.NoButton)
    assert b.points["r_elbow"] == before["points"]["r_elbow"]
    assert b.points["r_wrist"] != before["points"]["r_wrist"]
    e.undo()
    assert b.points == before["points"]
    e.pages.setCurrentIndex(1)
    right_click(b, b.dot("l_knee"))
    assert e.pages.currentIndex() == 1 and set(b.pins) == {"l_knee", "r_elbow"}
    assert b.pin_feet == ("l_",) and b.pin_hands == ("l_",)
    e.add_model()
    assert not b.pins
    # O botão pode vir apenas na máscara de botões da caneta.
    pos = b.dot("head")
    send(b, QEvent.TabletPress, pos, Qt.NoButton, Qt.RightButton)
    send(b, QEvent.TabletRelease, pos, Qt.NoButton, Qt.NoButton)
    assert b.pins == ("head",)
    e.switch_model(0)
    assert set(b.pins) == {"l_knee", "r_elbow"}
    assert guides.valid(b.config())
    log("PASS histórico e travas por manequim sem mudar a aba nem os apoios")

    state, count, active = deepcopy(b.config()), len(e.previous), b.active
    for pen in (False, True):
        right_click(b, QPointF(1, 1), pen)
        e.handles.setChecked(False)
        right_click(b, b.dot("head"), pen)
        e.handles.setChecked(True)
        assert b.config() == state and len(e.previous) == count and b.active == active
    b.press(b.dot("head"))
    assert b.anchor is not None
    for pen in (False, True):
        right_click(b, b.dot("pelvis"), pen)
        assert b.anchor is not None and b.active == "head" and b.config() == state
    b.release()
    assert len(e.previous) == count
    e.reject()
    log("PASS fundo, pontos ocultos e arraste em andamento protegidos do clique direito")
