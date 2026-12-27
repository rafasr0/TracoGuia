"""A imagem é descartável. O gesto em JSON permanece legível e independente."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PyQt5.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
from PyQt5.QtGui import QImage
from PyQt5.QtWidgets import QApplication, QDialog

from tracoguia import guides, i18n, posture, previews, rig3d, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.library import PoseLibrary
from tracoguia.shelf import PoseDialog

send = runpy.run_path(str(Path(__file__).with_name("pin_click.py")))["send"]


def events(ms=100):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()


def disk(root, log):
    store = PoseLibrary(root / "poses")
    source = scene3d.model(guides.default())
    uid = store.save("Saudação", source)
    path = store.folder / (uid + ".json")
    thumb = store.folder / "miniaturas" / (uid + ".png")
    original = path.read_bytes()
    data = json.loads(original)
    assert data["version"] == 1 and set(data["pose"]) == {"name", "gesture"}
    assert thumb.is_file() and thumb.stat().st_size < 512 * 1024
    image = QImage(str(thumb))
    assert image.size() == previews.THUMB_SIZE and image.text("TracoGuia")
    assert "Saudação" not in image.text()
    with patch.object(previews, "render", side_effect=AssertionError("cache")):
        assert store.thumbnail(uid, source) == image
        assert store.thumbnail(uid, dict(source, x=80, turn=35, top=2)) == image
    # Pose salva na versão anterior e imagem ilegível.
    thumb.unlink()
    assert store.thumbnail(uid, source).size() == image.size()
    assert QImage(str(thumb)) == image
    thumb.write_bytes(b"incomplete")
    assert store.thumbnail(uid, source).size() == image.size()
    assert QImage(str(thumb)) == image
    other = dict(source, fat=55, proportions={"head": 130})
    assert store.thumbnail(uid, other) != image
    assert QImage(str(thumb)).text("TracoGuia") != image.text("TracoGuia")
    assert path.read_bytes() == original
    store.remove(uid)
    assert not thumb.exists() and not path.exists()
    # Um arquivo no lugar da pasta impede gravar o PNG. Preservar os dois arquivos.
    store = PoseLibrary(root / "bloqueio")
    store.folder.mkdir()
    conflict = store.folder / "miniaturas"
    conflict.write_bytes(b"keep")
    uid = store.save("Passo", source)
    assert store.items()[0][0] == uid
    assert not store.thumbnail(uid, source).isNull()
    store.remove(uid)
    assert conflict.read_bytes() == b"keep"
    log("PASS PNG automático, reuso, regeneração, mudança de medidas, exclusão e falha de escrita")


def pick(dialog, row, double=False):
    entries = dialog.entries
    rect = entries.visualItemRect(entries.item(row))
    assert entries.viewport().rect().contains(rect.center())
    at = QPointF(rect.center())
    send(entries.viewport(), QEvent.MouseButtonPress, at, Qt.LeftButton, Qt.LeftButton)
    send(entries.viewport(), QEvent.MouseButtonRelease, at, Qt.LeftButton, Qt.NoButton)
    if double:
        send(entries.viewport(), QEvent.MouseButtonDblClick, at, Qt.LeftButton, Qt.LeftButton)
        send(entries.viewport(), QEvent.MouseButtonRelease, at, Qt.LeftButton, Qt.NoButton)


def gallery(e, store, log):
    original = deepcopy(e.board.config())
    d = PoseDialog(e, store)
    d.setAttribute(Qt.WA_DontShowOnScreen)
    d.resize(768, 584)
    d.show()
    d.grab()
    events(290)
    assert d.collection == 1 and d.entries.count() == 6 and d.view.count() == 6
    assert not d.remove_btn.isVisible() and not store.folder.exists()
    for row in range(d.entries.count()):
        pick(d, row)
        assert not d.entries.item(row).icon().isNull()
        assert d.entries.currentRow() == row and d.selection and d.isVisible()
        left = d.scene_preview.pixmap().toImage()
        assert not left.isNull()
        for view in range(6):
            d.view.setCurrentIndex(view)
            assert not d.preview.pixmap().isNull()
            assert d.scene_preview.pixmap().toImage() == left
            assert e.board.config() == original
    d.name_box.setText("Z · Minha pose")
    d.save_btn.click()
    assert d.collection == 0 and d.entries.count() == 1
    assert d.entries.currentItem().text() == "Z · Minha pose"
    assert not d.entries.currentItem().icon().isNull()
    ((uid, record),) = store.items()
    assert record["gesture"] == json.loads(json.dumps(posture.capture(e.board.members()[0])))
    thumb = store.folder / "miniaturas" / (uid + ".png")
    assert thumb.exists()
    d.reject()
    thumb.unlink()
    # Coleção maior do que a janela e uma entrada inválida.
    broken = store.folder / ("0"*32 + ".json")
    broken.write_bytes(b"bad")
    for i in range(29):
        store.save("Gesto %02d" % i, dict(e.board.members()[0], points=rig3d.preset(i % 5)))
    d = PoseDialog(e, store)
    d.setAttribute(Qt.WA_DontShowOnScreen)
    d.show()
    d.grab()
    assert d.collection == 0 and d.entries.count() == 30 and store.skipped == 1
    for row in range(30):
        d.entries.setCurrentRow(row)
        d.entries.scrollToItem(d.entries.currentItem())
        assert not d.entries.currentItem().icon().isNull()
    assert sum(not d.entries.item(r).icon().isNull() for r in range(30)) <= 24
    d.entries.setCurrentRow(0)
    assert not d.entries.currentItem().icon().isNull()
    d.entries.setCurrentRow(29)
    assert thumb.exists()
    for w, h in ((556, 485), (808, 710), (686, 519)):
        d.resize(w, h)
        events()
        item = d.entries.currentItem()
        assert item.text() == record["name"] and not item.icon().isNull()
        assert d.entries.viewport().rect().contains(d.entries.visualItemRect(item).center())
    d.collections.setCurrentIndex(1)
    d.collections.setCurrentIndex(0)
    assert d.entries.currentRow() == 29
    d.reject()
    assert e.board.config() == original and broken.read_bytes() == b"bad"
    log("PASS galeria, seis exemplos × seis ângulos, salvar a pose do editor, 30 poses e cache limitado")


def from_menu(e, store, log):
    e.pose_library = store
    old = deepcopy(e.board.config())
    selected, issues = [], []
    e.quad_btn.click()

    def interact():
        d = QApplication.activeModalWidget()
        try:
            assert isinstance(d, PoseDialog)
            assert d.collections.tabText(1) == "Examples"
            d.collections.setCurrentIndex(1)
            d.grab()
            pick(d, 1, double=True)
            assert d.result() == QDialog.Accepted
            selected.append(deepcopy(d.selection))
        except Exception as exc:
            issues.append(exc)
        finally:
            if d is not None and d.isVisible():
                d.reject()

    QTimer.singleShot(90, interact)
    e.presets.activated[int].emit(e.presets.findData("gallery"))
    if issues:
        raise issues[0]
    assert e.presets.currentIndex() == 0 and e.board.quad
    assert selected and selected[0] == (e.board.points, e.board.floor_level)
    assert old["points"] != e.board.points
    e.undo()
    assert e.board.config() == old
    log("PASS abrir pelo menu, aplicar com duplo clique em quatro vistas e desfazer")


def test(log):
    original = i18n.current()
    with TemporaryDirectory(dir="local") as tmp:
        root = Path(tmp)
        disk(root, log)
        i18n.set_language("pt_BR")
        e = PoseEditor(guides.default())
        e.setAttribute(Qt.WA_DontShowOnScreen)
        e.set_camera(28, 13)
        e.resize(900, 680)
        e.show()
        e.grab()
        try:
            store = PoseLibrary(root / "galeria")
            gallery(e, store, log)
            i18n.set_language("en")
            from_menu(e, store, log)
        finally:
            e.reject()
            i18n.set_language(original)
