"""Medições opcionais no KritaRunner. Nenhum limite depende do computador."""
from copy import deepcopy
from math import sin
from pathlib import Path
import runpy
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from PyQt5.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
from PyQt5.QtWidgets import QApplication

from tracoguia import guides, pose_samples, posture, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.library import PoseLibrary

send = runpy.run_path(str(Path(__file__).with_name("pin_click.py")))["send"]


def settle(b):
    start = perf_counter()
    while b.quad and b.quad.pending:
        assert perf_counter() - start < 10
        loop = QEventLoop()
        QTimer.singleShot(10, loop.quit)
        loop.exec_()
    if b.quad:
        b.grab()
    return round(1000 * (perf_counter() - start))


def drag_case(log, n, views, clothes):
    e = PoseEditor(dict(guides.default(), top=clothes, bottom=clothes))
    e.setAttribute(Qt.WA_DontShowOnScreen)
    e.resize(960, 714)
    e.set_camera(36, 12)
    e.mode.setCurrentIndex(2)
    e.show()
    b = e.board
    for _ in range(n-1):
        e.add_model(True)
    b.select("r_wrist")
    if views == 4:
        e.quad_btn.click()
    b.grab()
    settle(b)
    at = b.dot("r_wrist")
    before = deepcopy(b.points)
    send(b, QEvent.MouseButtonPress, at, Qt.LeftButton, Qt.LeftButton)
    assert b.anchor and b.active == "r_wrist"
    frames = []
    for i in range(21):
        dest = at + QPointF(9+i, -16 + 5*sin(i*.6))
        start = perf_counter()
        send(b, QEvent.MouseMove, dest, Qt.NoButton, Qt.LeftButton)
        b.grab()
        frames.append((perf_counter()-start)*1000)
    assert b.points != before
    start = perf_counter()
    send(b, QEvent.MouseButtonRelease, dest, Qt.LeftButton, Qt.NoButton)
    b.grab()
    release = (perf_counter()-start)*1000
    detail = settle(b)
    buffers = sum(im.width()*im.height()*im.depth()//8 for _, im in b.quad.frames) if b.quad else 0
    log("PERF Realista %d corpo(s), %d vista(s), roupa %d" % (n, views, clothes),
        "primeiro %.1f ms, mediana de 20 arrastes %.1f ms, soltar %.1f ms, detalhe +%d ms, imagens %.2f MiB" %
        (frames[0], median(frames[1:]), release, detail, buffers / 1024**2))
    e.reject()
    e.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test(log):
    for count, clothes in ((1, 0), (1, 2), (4, 0), (4, 2)):
        for views in (1, 4):
            drag_case(log, count, views, clothes)
    source = scene3d.model(guides.default())
    with TemporaryDirectory(dir="local") as folder:
        store = PoseLibrary(Path(folder))
        sizes, times = [], []
        for _, record in pose_samples.examples():
            points, level = posture.transfer(record["gesture"], source)
            start = perf_counter()
            uid = store.save(record["name"], dict(source, points=points, floor_level=level))
            times.append((perf_counter()-start)*1000)
            sizes.append(store._thumbnail_path(uid).stat().st_size / 1024)
        log("PERF PNG %.1f–%.1f KiB, mediana de gravação de JSON e PNG %.1f ms" %
            (min(sizes), max(sizes), median(times)))
