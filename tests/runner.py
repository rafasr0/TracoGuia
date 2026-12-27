"""Prova de integração. Executar dentro do kritarunner, com a pasta local disponível."""
import os
import runpy
from pathlib import Path
from PyQt5.QtCore import QEventLoop, QPointF, QTimer
from PyQt5.QtGui import QFontMetrics
from PyQt5.QtWidgets import QAction
from tracoguia import i18n, layers
from tracoguia import rig3d as rig, guides, clothes
from tracoguia.editor import PoseEditor
from tracoguia.panel import StudyDock, new_document


def log(*parts):
    print(*parts, file=report, flush=True)


def data(doc, node):
    return bytes(node.pixelData(0, 0, doc.width(), doc.height()))


# Os exemplos históricos abaixo verificam os rótulos originais em português.
# A prova de idioma executa as duas interfaces e restaura o perfil do runner.
i18n.set_language("pt_BR")
doc = app.createDocument(900, 980, "Teste", "RGBA", "U8", "", 144.0)
bg = doc.activeNode() or doc.rootNode().childNodes()[0]
bg.setName("Meu traço")
bg.setPixelData(b"\x20\x30\x50\xff", 7, 7, 1, 1)
old = data(doc, bg)
assert not layers.lookup(doc)
log("Documento em branco, inicializando")
guide, ink = layers.attach(doc, guides.default(), 60)
doc.waitForDone()
assert data(doc, bg) == old and len(doc.rootNode().childNodes()) == 3
assert ink.uniqueId() != bg.uniqueId() and ink.uniqueId() != guide.uniqueId()
assert guide.locked() and not ink.locked()
assert guide.opacity() == 153
assert layers.lookup(doc)[0].uniqueId() == guide.uniqueId()
ink.setPixelData(b"\x10\x20\x99\xff" * 32, 40, 100, 32, 1)
sample = data(doc, ink)
before = data(doc, guide)
assert any(before)
log("Camadas ok", [n.name() for n in doc.rootNode().childNodes()])
settings = guides.default()
settings.update(points=rig.preset(2), top=2, bottom=2, yaw=40, pitch=30)
layers.update(doc, settings, 80)
doc.waitForDone()
assert data(doc, guide) != before and data(doc, ink) == sample and data(doc, bg) == old
assert len(doc.rootNode().childNodes()) == 3
layers.visibility(doc, False)
doc.waitForDone()
assert not guide.visible() and data(doc, ink) == sample
layers.visibility(doc, True)
assert guide.visible()
assert layers.lookup(doc)[1]["config"]["top"] == 2
log("Atualização, opacidade, espelhamento e visibilidade ok")
output = str(Path("local/prova.kra").resolve())
doc.setBatchmode(True)
assert doc.saveAs(output)
doc.waitForDone()
doc.close()
doc = app.openDocument(output)
doc.waitForDone()
log("KRA reaberto", doc.annotationTypes())
guide, state = layers.lookup(doc)
assert state["config"]["top"] == 2
layers.update(doc, guides.default(), 50)
doc.waitForDone()
guide.setLocked(False)
guide.setPixelData(b"\x0a\x01\x22\xff", 0, 0, 1, 1)
guide.setLocked(True)
try:
    layers.update(doc, settings, 75)
    raise AssertionError("A intervenção deveria bloquear a atualização")
except ValueError:
    pass
assert bytes(guide.pixelData(0, 0, 1, 1)) == b"\x0a\x01\x22\xff"
log("Proteção de camada editada ok")
doc.setModified(False)
doc.close()
bad = app.createDocument(400, 400, "16 bits", "RGBA", "U16", "", 144.0)
try:
    layers.attach(bad, guides.default(), 90)
    raise AssertionError("Profundidade incompatível aceita")
except ValueError:
    pass
assert len(bad.rootNode().childNodes()) == 1
bad.close()
log("PASS camadas")

def spin(ms=120):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()

def shot(widget, name):
    widget.ensurePolished()
    widget.grab()
    spin(45)
    assert widget.grab().save(str(Path("local", name + ".png").resolve()))

runpy.run_path("tests/language_cases.py")["test"](app, log)
runpy.run_path("tests/mouse_cases.py")["test"](log)
runpy.run_path("tests/quad_cases.py")["test"](log)
runpy.run_path("tests/gallery_cases.py")["test"](log)
if os.environ.get("TRACOGUIA_BENCHMARK") == "1":
    runpy.run_path("tests/performance.py")["test"](log)
runpy.run_path("tests/contacts.py")["test"](shot, log)
runpy.run_path("tests/feet.py")["test"](shot, log)
runpy.run_path("tests/floor_pose.py")["test"](app, shot, log)
runpy.run_path("tests/supports.py")["test"](app, shot, log)
runpy.run_path("tests/poses.py")["test"](app, shot, log)
runpy.run_path("tests/library_cases.py")["test"](log)
runpy.run_path("tests/reuse.py")["test"](app, shot, log)
runpy.run_path("tests/pin_click.py")["test"](shot, log)
runpy.run_path("tests/measures.py")["test"](app, shot, log)
runpy.run_path("tests/physique.py")["test"](app, shot, log)
runpy.run_path("tests/multi.py")["test"](app, shot, log, data)

for i, name in enumerate(["Personagem", "Roupa", "Cores"]):
    img = Path("local/Referencias", name + ".png").resolve()
    if img.is_file():
        app.writeSetting("tracoguia", "ref%d" % i, img.as_posix())
panel = StudyDock()
panel.resize(227, 620)
spin()
shot(panel, "painel")
assert not panel.quick.isVisibleTo(panel) and not panel.expand.isChecked()
assert panel.prepare_action.isVisible() and panel.new_button.isVisibleTo(panel)
assert not panel.edit_button.isVisibleTo(panel)
panel._quick(3)
assert panel.expand.isChecked() and panel.checks["l_arm"].accessibleName() == "Braço esquerdo"
panel._quick(1)
assert panel._values()[0]["parts"] == ["skeleton"]
panel.checks["r_leg"].click()
assert panel._values()[0]["parts"] == ["skeleton", "r_leg"]
panel.top.setCurrentIndex(4)
panel.bottom.setCurrentIndex(2)
shot(panel, "lista")
panel._quick(2)
assert not panel._values()[0]["parts"] and panel._values()[0]["bottom"] == 2
panel.top.setCurrentIndex(6)
assert panel.bottom.isHidden()
panel._quick(0)
assert panel._values()[0]["parts"] == guides.BODY
panel.expand.click()
panel.tabs.setCurrentIndex(2)
spin()
shot(panel, "referencias")
bar = panel.tabs.tabBar()
bold = bar.font()
bold.setBold(True)
assert bar.tabRect(2).width() >= QFontMetrics(bold).horizontalAdvance(panel.tabs.tabText(2)) + 10
panel.resize(243, 620)
for i in range(3):
    panel.refs.category.setCurrentIndex(i)
    preview = panel.refs.preview
    if preview.image.isNull():
        continue
    picked = []
    preview.sampled.connect(picked.append)
    preview._sample(preview.image_rect().center())
    assert picked and picked[-1].isValid()
    log("Referência", i, picked[-1].name())
panel.tabs.setCurrentIndex(0)
panel.resize(227, 400)
spin()
shot(panel, "pequeno")
doc = new_document()
starter = dict(guides.default(), points=rig.preset(4), yaw=32, pitch=12)
guide, ink = layers.attach(doc, starter, 65)
doc.waitForDone()
output = str(Path("local/Pose 3D.kra").resolve())
doc.setBatchmode(True)
assert doc.saveAs(output)
doc.waitForDone()
log("Estudo salvo", [n.name() for n in doc.rootNode().childNodes()],doc.activeNode().name() if doc.activeNode() else None)
doc.close()
log("PASS prévia")
editor = PoseEditor(dict(guides.default(), top=2, bottom=1))
editor.resize(813, 780)
shot(editor, "editor")
assert [editor.pages.tabText(i) for i in range(editor.pages.count())] == ["Pose", "Corpo", "Cena"]
assert not editor.tools.isChecked() and editor.sidebar.isHidden()
editor.tools.click()
assert not editor.sidebar.isHidden()
for page, (first, second) in enumerate(((editor.supports, editor.adjust),
                                        (editor.physique, editor.measure_section),
                                        (editor.arrange, editor.visual))):
    editor.pages.setCurrentIndex(page)
    assert first.isChecked() and not first.content.isHidden() and second.content.isHidden()
    assert all(w.isVisibleTo(editor) for w in (editor.model_box, editor.undo_btn, editor.apply_btn,
                                                editor.fullscreen_btn, editor.views))
    second.click()
    assert not first.isChecked() and first.content.isHidden()
    assert second.isChecked() and not second.content.isHidden()
    first.click()
    assert not second.isChecked() and second.content.isHidden()
editor.pages.setCurrentIndex(0)
assert editor.flip.isHidden()
editor.board.select("r_elbow")
editor.adjust.click()
assert not editor.flip.isHidden()
shot(editor, "ajustes")
editor.adjust.click()
editor.board.select("pelvis")
log("PASS controles recolhidos, dica contextual e dobra por seleção")
board = editor.board
for i in range(len(rig.PRESETS)):
    editor.load_pose(i + 1)
    editor.set_camera(0, 0)
    shot(editor, "pose%d" % i)
    assert rig.valid(board.points)
    for key in rig.LABELS:
        editor.mode.setCurrentIndex(1)
        pt = board.dot(key)
        board.press(pt)
        assert board.active == key, (board.active, key)
        old = board.points.copy()
        board.drag(pt + QPointF(5, -6))
        board.release()
        assert rig.valid(board.points) and board.points[key] != old[key]
        assert all(board.points[k] == old[k] for k in old if k != key)
        editor.undo()
        assert board.points == old
        editor.redo()
        assert board.points[key] != old[key]
        editor.undo()
        editor.mode.setCurrentIndex(0)
        board.press(board.dot(key))
        board.drag(pt + QPointF(-5, 10))
        board.release()
        assert rig.valid(board.points) and board.points[key] != old[key], (i,key)
        editor.undo()
        assert board.points == old
from tracoguia.camera import Camera
from math import dist
from tracoguia import body3d, floor3d
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtCore import QEvent, Qt
editor.load_pose(1)
level = board.floor_level
assert board.show_floor and abs(level - floor3d.ground_y(board.points)) < 1e-5
editor.load_pose(4)
assert board.floor_level != level
editor.undo()
assert board.floor_level == level
for yaw in (0, 90):
    editor.set_camera(yaw, 0)
    for key, pivot in (("neck", "chest"), ("r_shoulder", "chest"), ("r_hip", "pelvis")):
        board.select(key)
        at = board.dot(key)
        old = board.points
        board.press(at)
        assert board.active == key
        board.drag(at + QPointF(370, -123))
        board.release()
        assert board.points != old
        assert abs(dist(board.points[key], board.points[pivot]) - dist(old[key], old[pivot])) < 1e-5
        assert level == board.floor_level
        editor.undo()
        assert board.points == old
editor.set_camera(0, 0)
board.select("neck")
editor.z.setValue(430)
assert dist(board.points["neck"], board.points["chest"]) < 81
editor.undo()
board.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.ShiftModifier))
assert board.points["neck"] != old["neck"] and dist(board.points["neck"], board.points["chest"]) < 81
editor.undo()
editor.mode.setCurrentIndex(1)
editor.z.setValue(490)
damaged = board.points
assert dist(damaged["neck"], damaged["chest"]) > 400
editor.repair.click()
assert board.linked and dist(board.points["neck"], board.points["chest"]) < 81
editor.undo()
assert board.points == damaged
editor.undo()
assert board.points == old
editor.replace(rig.move(board.points, "pelvis", 300, 293, 0))
assert level == board.floor_level and abs(floor3d.ground_y(board.points) - level + 120) < 1e-5
editor.floor.setChecked(False)
assert not board.show_floor
editor.ground_btn.click()
assert board.show_floor and abs(floor3d.ground_y(board.points) - level) < 1e-5
editor.undo()
assert abs(floor3d.ground_y(board.points) - level + 120) < 1e-5
editor.redo()
assert abs(floor3d.ground_y(board.points) - level) < 1e-5
editor.load_pose(1)
editor.set_camera(38, 24)
shot(editor, "chao")
editor.wire.setChecked(True)
shot(editor, "estrutura")
editor.wire.setChecked(False)
editor.set_camera(0, 0)
log("PASS chão, apoio, restaurar, arraste frontal e lateral, profundidade, setas e histórico")

# Eventos da caneta no widget real. Não dependem do driver físico.
from PyQt5.QtGui import QTabletEvent
from PyQt5.QtWidgets import QApplication
tablet = PoseEditor(guides.default())
tablet.resize(813, 780)
shot(tablet, "frente")
b = tablet.board
tablet.set_camera(26, 12)
for key, delta in (("neck", (350, 126)), ("l_shoulder", (-300, -60)),
                   ("r_hip", (120, -60)), ("waist", (-450, 130)), ("pelvis", (0, 105))):
    b.select(key)
    start = b.dot(key)
    end = start + QPointF(*delta)
    old = b.points
    for what, point in ((QEvent.TabletPress, start), (QEvent.TabletMove, end), (QEvent.TabletRelease, end)):
        released = what == QEvent.TabletRelease
        evt = QTabletEvent(what, point, point, QTabletEvent.Stylus, QTabletEvent.Pen,
                           0.0 if released else 0.7, 0, 0, 0., 0., 0, Qt.NoModifier, 42,
                           Qt.NoButton if what == QEvent.TabletMove else Qt.LeftButton,
                           Qt.NoButton if released else Qt.LeftButton)
        QApplication.sendEvent(b, evt)
        assert evt.isAccepted()
    assert b.active == key and b.points != old
    assert b.anchor is None and rig.valid(b.points)
    for a, z in (("neck", "chest"), ("l_shoulder", "neck"), ("r_hip", "pelvis"), ("waist", "pelvis")):
        assert abs(dist(b.points[a], b.points[z]) - dist(old[a], old[z])) < 1e-6
    if key in ("r_hip", "pelvis"):
        for k in ("l_foot", "r_foot", "l_ankle", "r_ankle"):
            assert b.points[k] == old[k]
        assert floor3d.soles(b.points) == floor3d.soles(old)
    shot(tablet, "caneta-" + key)
    tablet.undo()
    assert old == b.points
log("PASS caneta simulada com QTabletEvent")

squat = PoseEditor(guides.default())
# Janela nativa transparente: mede o monitor sem tomar foco nem capturar a caneta.
squat.setAttribute(Qt.WA_ShowWithoutActivating)
squat.setWindowFlags(squat.windowFlags() | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
squat.setWindowOpacity(0.)
squat.resize(813, 780)
squat.show()
spin()
base_size = squat.size()
b = squat.board
assert b.pin_feet == ("l_", "r_") and all(c.isChecked() for c in squat.foot_checks.values()) and b.active == "pelvis"
feet = ("l_foot", "r_foot", "l_ankle", "r_ankle")
for i in range(5):
    squat.load_pose(i + 1)
    origin = b.points
    squat.ground_btn.click()
    assert all(abs(h - b.floor_level) < 1e-5 for h in floor3d.soles(b.points))
    if b.points != origin:
        squat.undo()
        assert b.points == origin
squat.load_pose(1)
for yaw, pitch in ((0, 0), (40, 8), (90, 0), (66, 13)):
    squat.set_camera(yaw, pitch)
    b.select("pelvis")
    dots = {key:b.dot(key) for key in feet}
    old = b.points
    at = b.dot("pelvis")
    b.press(at)
    b.drag(at + QPointF(0, 119))
    b.release()
    assert b.points["pelvis"][1] > 500
    assert all(b.points[k] == old[k] and (b.dot(k) - dots[k]).manhattanLength() < 1e-5 for k in feet)
    assert list(floor3d._feet(b.points)) == list(floor3d._feet(old))
    for key in ("l_knee", "r_knee"):
        assert b.points[key][2] > old[key][2] + 25
    squat.undo()
    assert b.points == old
    squat.redo()
    assert b.points["pelvis"][1] > 500
    if yaw != 66:
        squat.undo()
shot(squat, "agachamento")
log("PASS agachamento em 4 vistas, solas e pontos fixos na tela, apoio das 5 poses")
pose = b.points.copy()
squat.fullscreen_btn.click()
spin()
assert squat.isFullScreen() and "Sair" in squat.fullscreen_btn.text()
shot(squat, "telacheia")
log("Tela cheia", squat.width(), squat.height(), "janela", base_size.width(), base_size.height())
assert squat.size() == squat.screen().geometry().size(), (squat.size(), squat.screen().geometry())
for key, fullscreen in ((Qt.Key_Escape, False), (Qt.Key_F11, True), (Qt.Key_F11, False)):
    QApplication.sendEvent(b, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))
    spin(55)
    assert squat.isVisible() and squat.isFullScreen() == fullscreen
    assert b.points == pose and b.active == "pelvis" and b.yaw == 66
assert squat.size() == base_size, (squat.size(), base_size)
squat.undo()
assert b.points == old
log("PASS tela cheia, botão, F11, Esc, restauração de tamanho, pose e histórico")
squat.set_camera(0, 0)
b.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Down, Qt.ShiftModifier))
assert b.points["pelvis"][1] > old["pelvis"][1] and all(b.points[k] == old[k] for k in feet)
squat.undo()
squat.z.setValue(52)
assert b.points["pelvis"][2] == 52 and all(b.points[k] == old[k] for k in feet)
squat.undo()
for check in squat.foot_checks.values():
    check.click()
b.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Down, Qt.ShiftModifier))
assert b.points["r_foot"][1] > old["r_foot"][1]
squat.mode.setCurrentIndex(1)
assert not any(c.isEnabled() for c in squat.foot_checks.values())
squat.reject()
log("PASS apoio nas setas e na profundidade, soltar pés e modo livre")

# Estudo articulado para reproduzir o teste com a caneta.
p = rig.move(rig.preset(), "pelvis", 300, 548, -105, pin_feet=True)
p = rig.move(p, "waist", 300, 485, -75)
p = rig.move(p, "head", p["head"][0], p["head"][1], p["neck"][2] + 12)
for side, dx in (("l_", -9), ("r_", 9)):
    x, y, z = p[side + "shoulder"]
    p = rig.move(p, side + "elbow", x + dx, y + 10, z + 130)
    x, y, z = p[side + "elbow"]
    p = rig.move(p, side + "wrist", x + dx, y - 18, z + 115)
    x, y, z = p[side + "wrist"]
    p = rig.move(p, side + "hand", x, y - 5, z + 55)
example = dict(guides.default(), points=p, yaw=55, pitch=11, parts=guides.BODY + ["floor"],
               floor_level=floor3d.ground_y(p))
demo = PoseEditor(example)
demo.resize(813, 780)
shot(demo, "apoio")
demo.reject()
doc = new_document()
guide, ink = layers.attach(doc, example, 65)
doc.waitForDone()
doc.setBatchmode(True)
example_file = str(Path("local/Agachamento.kra").resolve())
assert doc.saveAs(example_file)
doc.waitForDone()
doc.close()
doc = app.openDocument(example_file)
doc.waitForDone()
guide, state = layers.lookup(doc)
assert {k:tuple(v) for k,v in state["config"]["points"].items()} == p
assert all(p[k] == rig.preset()[k] for k in feet)
doc.setModified(False)
doc.close()
log("PASS estudo de agachamento em KRA")

desk = PoseEditor(guides.default())
desk.resize(813, 780)
desk.set_camera(48, 15)
model = desk.board
shot(desk, "antes-mesa")
assert model.table is None and model.pin_hands == ()
desk.supports.setChecked(True)
desk.table_btn.click()
assert model.pin_hands == ("l_", "r_") and model.table and model.show_table
assert model.active == "chest"
saved = model.points.copy()
table = model.table
shot(desk, "mesa-alta")
desk.undo()
assert model.table is None and not model.pin_hands and model.points == rig.preset()
desk.redo()
assert model.points == saved and model.table == table
def palms(points):
    return [piece["rings"] for piece in body3d.build(points) if piece["name"].endswith("_hand")]

for palm in palms(saved):
    assert abs(max(v[1] for row in palm for v in row) - table[1]) < 1e-6
anchors = feet + ("l_wrist", "r_wrist", "l_hand", "r_hand")
for yaw, pitch in ((0, 0), (90, 0), (48, 15)):
    desk.set_camera(yaw, pitch)
    model.select("chest")
    dots = {key:model.dot(key) for key in anchors}
    start = model.dot("chest")
    for what, offset in [(QEvent.TabletPress, 0), (QEvent.TabletMove, 64), (QEvent.TabletRelease, 64)]:
        pt = start + QPointF(0, offset)
        evt = QTabletEvent(what, pt, pt, QTabletEvent.Stylus, QTabletEvent.Pen, .6, 0, 0, 0., 0., 0,
                           Qt.NoModifier, 42, Qt.LeftButton, Qt.LeftButton)
        QApplication.sendEvent(model, evt)
        assert evt.isAccepted()
    assert model.points["chest"][1] > saved["chest"][1] + 50
    assert all(model.points[k] == saved[k] for k in anchors)
    assert all((model.dot(k) - dots[k]).manhattanLength() < 1e-4 for k in anchors)
    assert palms(saved) == palms(model.points)
    assert all(dist(model.points[s+"elbow"], saved[s+"elbow"]) > 10 for s in model.pin_hands)
    assert model.table == table
    desk.undo()
    assert model.points == saved
desk.redo()
shot(desk, "mesa-baixa")
model.select("waist")
desk.z.setValue(10)
assert palms(saved) == palms(model.points) and model.points["waist"] != saved["waist"]
desk.undo()
desk.table_visible.click()
assert not model.show_table and model.pin_hands == ("l_", "r_")
desk.table_visible.click()
model.select("chest")
model.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Down, Qt.ShiftModifier))
assert all(model.points[k] == saved[k] for k in anchors)
desk.undo()
desk.hand_checks["l_"].click()
assert model.pin_hands == ("r_",)
desk.mirror_pose()
assert model.pin_hands == ("l_",)
desk.undo()
assert model.pin_hands == ("r_",) and model.table == table
desk.hand_checks["l_"].click()
desk.mode.setCurrentIndex(1)
assert not desk.table_btn.isEnabled() and not desk.hand_checks["r_"].isEnabled()
desk.mode.setCurrentIndex(0)
log("PASS mesa e palmas fixas, caneta, setas, profundidade, espelho e histórico")
desk_config = dict(guides.default(), points=model.points, yaw=model.yaw, pitch=model.pitch,
                   parts=guides.BODY + ["floor","table"], table=table, pin_hands=list(model.pin_hands),
                   frame=model.frame, floor_level=model.floor_level)
assert guides.valid(desk_config)
assert not guides.valid(dict(desk_config, pin_hands=["x_"]))
assert not guides.valid(dict(desk_config, table=[1,2,3]))
assert not guides.valid(dict(desk_config, table=[1,2,3,float('inf')]))
panel._load(desk_config)
assert panel._values()[0] == desk_config and panel.checks["table"].isChecked()
desk.reject()
doc = new_document()
guide, ink = layers.attach(doc, desk_config, 65)
doc.waitForDone()
doc.setBatchmode(True)
desk_file = str(Path("local/Apoio na mesa.kra").resolve())
assert doc.saveAs(desk_file)
doc.waitForDone()
doc.close()
doc = app.openDocument(desk_file)
doc.waitForDone()
guide, state = layers.lookup(doc)
assert state["config"]["table"] == table and state["config"]["pin_hands"] == ["l_","r_"]
reloaded = PoseEditor(state["config"])
assert reloaded.board.pin_hands == ("l_", "r_") and reloaded.table_visible.isChecked()
assert reloaded.board.points == desk_config["points"] and reloaded.board.active == "chest"
shot(reloaded, "mesa-reaberta")
reloaded.reject()
doc.setModified(False)
doc.close()
log("PASS apoio de mãos salvo e reaberto em KRA")
for i in range(5):
    points = rig.preset(i)
    verts = [v for piece in body3d.build(points) for ring in piece["rings"] for v in ring]
    for yaw in (-180, -135, -90, -45, 0, 45, 90, 135, 180):
        for pitch in (-85, -48, 0, 48, 85):
            cam = Camera(points, yaw, pitch)
            for v in points.values():
                assert dist(cam.unproject(*cam.project(v)), v) < 1e-6
            for v in verts:
                x, y, _ = cam.project(v)
                assert 0 < x < 600 and 0 < y < 840, (i, yaw, pitch, x, y)
log("PASS 225 vistas 3D, enquadramento e desprojeção")
editor.board.select("r_wrist")
editor.load_pose(5)
old = editor.board.points.copy()
editor.invert()
assert editor.board.points["r_wrist"] == old["r_wrist"] and editor.board.points["r_elbow"] != old["r_elbow"]
editor.undo()
assert editor.board.points == old
editor.mode.setCurrentIndex(1)
editor.z.setValue(111)
assert editor.board.points["r_wrist"][2] == 111
editor.undo()
editor.mode.setCurrentIndex(0)
editor.board.press(QPointF(4, 4))
editor.board.drag(QPointF(-64, 61))
editor.board.release()
assert editor.board.yaw != 0 and editor.board.pitch > 0 and editor.board.points == old
editor.set_camera(48, 24)
shot(editor, "vista3d")
editor.set_camera(-90, 0)
editor.handles.setChecked(False)
shot(editor, "perfil")
editor.set_camera(10, -42)
shot(editor, "baixo")
editor.load_pose(1)
editor.set_camera(0, 0)
log("PASS 21 pontos x 5 poses x 2 modos, desfazer e refazer")
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtCore import Qt
sheet = QImage(1200, 1344, QImage.Format_RGB32)
sheet.fill(Qt.white)
painter = QPainter(sheet)
try:
    for i in range(20):
        top,bottom = ((0,0),(1,1),(2,2),(3,3),(4,4),(5,0),(6,0),(0,4),(2,3),(3,1))[i%10]
        cfg = dict(guides.default(), points=rig.preset(i // 5 if i < 15 else 4), top=top, bottom=bottom)
        cfg.update(yaw=(0,38,85,150,-55)[i % 5], pitch=(0,32,-30,10)[i // 5])
        im = layers.render(240, 336, cfg)
        painter.drawImage((i % 5) * 240, (i // 5) * 336, im)
finally:
    painter.end()
sheet.save("local/roupas.png")
floor_cfg = dict(guides.default(), parts=["floor"], yaw=37, pitch=25)
assert not guides.valid(dict(floor_cfg, floor_level=float('nan')))
assert not guides.valid(dict(floor_cfg, show_floor=1))
assert not guides.valid(dict(floor_cfg, pin_feet=1))
assert not guides.valid(dict(floor_cfg, frame=[0, 0, 0]))
assert not guides.valid(dict(floor_cfg, frame=[1., 0., float('nan')]))
floormap = layers.render(600, 840, floor_cfg)
pixels = floormap.constBits().asstring(600 * 840 * 4)
assert 20 < max(pixels[3::4]) < 255 and not any(pixels[:600 * 150 * 4])
assert layers.render(600, 840, dict(floor_cfg, show_floor=False)) == floormap
assert layers.render(600, 840, dict(floor_cfg, yaw=110)) != floormap
log("PASS transparência e projeção do piso na camada")
for part in guides.PARTS:
    cfg = dict(guides.default(), parts=[part])
    if part == "table":
        cfg["table"] = table
    im = layers.render(300, 420, cfg)
    assert any(im.constBits().asstring(300 * 420 * 4))
for top in range(len(clothes.TOPS)):
    for bottom in range(len(clothes.BOTTOMS)):
        c = dict(guides.default(), top=top, bottom=bottom, parts=[])
        image = layers.render(300, 420, c)
        assert any(image.constBits().asstring(300 * 420 * 4)) == bool(top or bottom)
log("PASS partes isoladas e combinações de roupas")
for name in ("Estudo de pose", "Corpo inteiro", "Pose 3D"):
    f = Path("dist" if name == "Estudo de pose" else "local", name + ".kra")
    if not f.is_file() and name != "Pose 3D":
        log("Sem exemplo antigo opcional", name)
        continue
    doc = app.openDocument(str(f.resolve()))
    doc.waitForDone()
    guide, state = layers.lookup(doc)
    assert ("angle" in state["config"]) == (name == "Estudo de pose")
    panel._load(state["config"])
    cfg, opacity = panel._values()
    assert cfg == state["config"]
    if name == "Corpo inteiro":
        assert "yaw" not in cfg
        panel.top.setCurrentIndex(1)
    elif "angle" in cfg:
        panel.angle.setValue(88)
        shot(panel, "antigo")
    else:
        panel.yaw, panel.pitch = -65, 31
        panel.show_floor = False
        panel.pin_feet = False
        panel.frame = [.92, 0., 5.]
        panel.floor_level = 791.25
        panel.checks["floor"].click()
        panel.points = rig.preset(3)
        panel.checks["head"].click()
        panel.top.setCurrentIndex(3)
        panel.bottom.setCurrentIndex(2)
    old = data(doc, guide)
    layers.update(doc, *panel._values())
    assert data(doc, guide) != old
    if name == "Pose 3D":
        doc.setBatchmode(True)
        assert doc.saveAs(str(Path("local/persistencia.kra").resolve()))
        doc.waitForDone()
    doc.setModified(False)
    doc.close()
doc = app.openDocument(str(Path("local/persistencia.kra").resolve()))
doc.waitForDone()
guide, state = layers.lookup(doc)
config = state["config"]
assert config["yaw"] == -65 and config["pitch"] == 31
assert not config["pin_feet"] and config["frame"] == [.92, 0., 5.]
assert config["floor_level"] == 791.25 and not config["show_floor"] and "floor" in config["parts"]
assert config["top"] == 3 and config["bottom"] == 2 and "head" not in config["parts"]
assert {k:tuple(v) for k,v in config["points"].items()} == rig.preset(3)
log("PASS carregamento dos exemplos disponíveis, lista e pose no KRA")
panel._doc = lambda: doc
panel._first_study = False
panel._sync()
before = data(doc, guide)
def simulate():
    dialog = panel.findChild(PoseEditor)
    assert not dialog.board.show_floor and dialog.board.floor_level == 791.25
    assert not any(c.isChecked() for c in dialog.foot_checks.values()) and dialog.board.frame == [.92, 0., 5.]
    for check in dialog.foot_checks.values():
        check.click()
    dialog.floor.click()
    dialog.mode.setCurrentText("Realista")
    dialog.ankle_check.setChecked(True)
    dialog.load_pose(3)
    dialog.view_preset(6)
    dialog.apply_btn.click()
QTimer.singleShot(100, simulate)
panel.edit_pose()
doc.waitForDone()
assert panel._realistic and panel._limit_ankles
reopened_modes = []
def check_movement():
    dialog = next(d for d in panel.findChildren(PoseEditor) if d.isVisible())
    reopened_modes.append((dialog.mode.currentText(), dialog.board.limit_ankles))
    dialog.ankle_check.setChecked(False)
    dialog.mode.setCurrentText("Articulado")
    dialog.reject()
QTimer.singleShot(100, check_movement)
panel.edit_pose()
assert reopened_modes == [("Realista", True)] and panel._realistic and panel._limit_ankles
log("PASS modo Realista mantido ao reabrir o editor e cancelar uma troca")
assert before != data(doc, guide)
assert layers.lookup(doc)[1]["config"]["pitch"] == -50
c = layers.lookup(doc)[1]["config"]
assert c.get("show_floor", True) and abs(c["floor_level"] - floor3d.ground_y(rig.preset(2))) < 1e-5
assert "floor" in c["parts"] and c.get("pin_feet", True) and "frame" not in c
log("PASS persistência do chão no KRA")
panel._quick(2)
assert not layers.lookup(doc)[1]["config"]["parts"]
panel.top.setCurrentIndex(5)
assert layers.lookup(doc)[1]["config"]["top"] == 5
panel._toggle()
assert not guide.visible()
panel._toggle()
assert guide.visible()
panel._doc = lambda: None
doc.setModified(False)
doc.close()
log("PASS Aplicar pose, câmera de baixo, Só roupa, maiô e visibilidade na tela")

# O wrapper fornecido a createActions deixa de existir antes do clique no menu.
import tracoguia
class Menu:
    def createAction(self, *args):
        return QAction("Traço Guia", panel)

    def dockers(self):
        raise AssertionError("Não reter a janela de createActions")

class Active:
    def instance(self): return self
    def activeWindow(self): return self
    def dockers(self): return [panel]

panel.setObjectName("tracoguia")
old_api = tracoguia.Krita
try:
    trigger = QAction("Abrir painel", panel)
    builder = Menu()
    builder.createAction = lambda *args: trigger
    tracoguia.OpenPanel(app).createActions(builder)
    tracoguia.Krita = Active()
    trigger.trigger()
    assert not panel.isHidden()
    panel.hide()
    log("PASS teste de regressão do comando de menu com janela simulada")
finally:
    tracoguia.Krita = old_api

# Estudo da composição. As cinco guias ficam independentes da pose 3D.
from PyQt5.QtGui import QColor
scene_layers = runpy.run_path("tests/cena.py")["make_guides"](2048)
doc = app.createDocument(2048, 2048, "Cena em quatro figuras", "RGBA", "U8", "", 144.0)
doc.setBatchmode(True)
paper = doc.rootNode().childNodes()[0]
paper.setName("Papel")
page = QImage(2048, 2048, QImage.Format_ARGB32)
page.fill(QColor("#fffdf9"))
assert paper.setPixelData(page.constBits().asstring(page.byteCount()), 0, 0, 2048, 2048)
paper.setLocked(True)
guide, ink = layers.attach(doc, dict(guides.default(), yaw=-20, pitch=-24), 63)
guide.setVisible(False)
group = layers.scene_group(doc, guide)
stage_nodes = []
for label, pic, opacity in scene_layers:
    node = doc.createNode(label, "paintlayer")
    assert group.addChildNode(node, None)
    assert node.setPixelData(pic.constBits().asstring(pic.byteCount()), 0, 0, 2048, 2048)
    node.setOpacity(opacity)
    stage_nodes.append(node)
from PyQt5.QtCore import QByteArray
stages = [stage_nodes[i] for i in (0,4,1,2,3)]
ids = "\n".join(n.uniqueId().toString() for n in stages)
doc.setAnnotation(layers.LESSON, "Composição em cinco etapas", QByteArray(ids.encode("ascii")))
group.setOpacity(206)
doc.refreshProjection()
doc.waitForDone()
assert len(group.childNodes()) == 5 and len(doc.rootNode().childNodes()) == 4
assert doc.thumbnail(960, 960).save("local/cena-krita.png")
for n in stages[1:]:
    n.setVisible(False)
doc.refreshProjection()
doc.waitForDone()
assert doc.thumbnail(768, 768).save("local/cena-primeira.png")
scene_file = str(Path("local/Cena em quatro figuras.kra").resolve())
assert doc.saveAs(scene_file)
doc.waitForDone()
doc.close()
doc = app.openDocument(scene_file)
doc.waitForDone()
guide, state = layers.lookup(doc)
group = layers.scene_group(doc)
assert len(group.childNodes()) == 5 and not guide.visible()
assert state["config"]["pitch"] == -24
panel._doc = lambda: doc
panel._sync()
panel.resize(243, 550)
if panel.expand.isChecked():
    panel.expand.click()
if panel.outfit.isChecked():
    panel.outfit.click()
shot(panel, "hud-cena")
items = layers.lesson_layers(doc)
assert len(items) == 5 and not panel.lesson.isHidden() and not panel.back.isEnabled()
assert sum(n.visible() for n in items) == 1
ink = next(n for n in doc.rootNode().childNodes() if n.name() == layers.INK)
assert ink.setPixelData(b"\x33\x22\x11\xff" * 32, 25, 35, 32, 1)
my_ink = data(doc, ink)
for i in range(1, 5):
    panel.forward.click()
    doc.waitForDone()
    assert sum(n.visible() for n in items) == i + 1
    assert data(doc, ink) == my_ink
assert not panel.forward.isEnabled()
for i in range(3, -1, -1):
    panel.back.click()
    doc.waitForDone()
    assert sum(n.visible() for n in items) == i+1
assert data(doc, ink) == my_ink
log("PASS 5 etapas da cena, avançar e voltar preservam a tinta")
panel.edit_button.setFocus()
def add_to_scene():
    dialog = next(d for d in panel.findChildren(PoseEditor) if d.isVisible())
    dialog.load_pose(1)
    dialog.apply_btn.click()
QTimer.singleShot(100, add_to_scene)
panel.edit_pose()
doc.waitForDone()
assert guide.visible() and panel.save_action.isEnabled()
panel._quick(3)
shot(panel, "hud-guia")
panel.save_action.trigger()
doc.waitForDone()
log("Cópia", panel.hint.text())
assert not guide.visible() and len(group.childNodes()) == 6
frozen = next(n for n in group.childNodes() if n.name() == "Pose 01")
assert not frozen.locked() and data(doc, frozen) == data(doc, guide)
saved = data(doc, frozen)
panel._quick(1)
doc.waitForDone()
assert data(doc, frozen) == saved and data(doc, guide) != saved
panel._toggle()
panel.save_action.trigger()
doc.waitForDone()
assert len(group.childNodes()) == 7 and any(n.name()=="Pose 02" for n in group.childNodes())
assert not guide.visible()
panel.forward.click()
doc.waitForDone()
assert all(n.visible() for n in group.childNodes() if n.name().startswith("Pose "))
assert data(doc, ink) == my_ink and data(doc, frozen) == saved
panel._doc = lambda: None
doc.setModified(False)
doc.close()
log("PASS cena KRA com 5 guias, criação de duas cópias independentes pelo painel e preservação dos traços")
