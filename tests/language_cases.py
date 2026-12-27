"""Troca imediata por menu em duas janelas e desenhos nos dois idiomas."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtWidgets import QAction, QApplication

from tracoguia import guides, i18n, layers, scene3d
from tracoguia.editor import PoseEditor
from tracoguia.language import LanguageSettings, settings
from tracoguia.library import Library, PoseLibrary
from tracoguia.panel import StudyDock
from tracoguia.shelf import LibraryDialog, PoseDialog


def test(app, log):
    before = i18n.current()
    saved = app.readSetting("tracoguia", "language", "")
    a, b = StudyDock(), StudyDock()
    action = QAction(a)
    settings.bind_action(action)
    receivers = settings.receivers(settings.action_title)
    closing = StudyDock()
    closing_action = QAction(closing)
    settings.bind_action(closing_action)
    assert settings.receivers(settings.action_title) == receivers + 1
    closing.deleteLater()
    QApplication.sendPostedEvents(closing, QEvent.DeferredDelete)
    assert settings.receivers(settings.action_title) == receivers
    for panel in (a, b):
        panel.setAttribute(Qt.WA_DontShowOnScreen)
        panel.resize(227, 520)
        panel.show()
        panel._first_study = False
        panel._doc = lambda: None
        panel._sync()
    QApplication.processEvents()
    doc = None
    try:
        with TemporaryDirectory(dir="local") as tmp:
            path = Path(tmp)
            for source, other in (("en", "pt_BR"), ("pt_BR", "en")):
                a.language_actions[source].trigger()
                assert i18n.current() == source
                en = source == "en"
                assert a.new_button.text() == ("New study" if en else "Novo estudo")
                assert b.language_actions[source].isChecked()
                assert a.tabs.tabText(0) == ("Guides" if en else "Guias")
                assert a.refs.category.itemText(1) == ("Clothing" if en else "Roupa")
                assert a.more.menu() == a.options
                doc = app.createDocument(480, 640, "Test", "RGBA", "U8", "", 144.)
                doc.setBatchmode(True)
                cfg = dict(guides.default(), top=2, bottom=2, yaw=23, pitch=8)
                guide, ink = layers.attach(doc, cfg, 65)
                doc.waitForDone()
                assert ink.name() == ("My drawing" if en else "Meu traço")
                names = [n.name() for n in doc.rootNode().childNodes()]
                pixel = bytes((15, 70, 195, 255))
                ink.setPixelData(pixel, 5, 10, 1, 1)
                doc.waitForDone()
                a._doc = lambda: doc
                a._sync()
                assert a.edit_button.isVisible() and a.save_action.isVisible()
                assert a.new_button.isHidden() and a.expand.isHidden()
                a._quick(3)
                assert a.expand.isVisible() and a.expand.isChecked()
                a._quick(0)
                assert a.expand.isHidden()
                a.outfit.setChecked(True)
                a.refs.category.setCurrentIndex(1)
                a.tabs.setCurrentIndex(1)
                a.alpha.setValue(48)
                initial = deepcopy(a._values())
                assert a.timer.isActive()
                b.language_actions[other].trigger()
                assert a.timer.isActive() and a._values() == initial
                assert a.tabs.currentIndex() == 1 and a.refs.category.currentIndex() == 1
                assert a.outfit.isChecked() and a.top.currentIndex() == 2 and a.bottom.currentIndex() == 2
                assert a.outfit.note.text() == ("2 peças" if en else "2 items")
                assert a.language_actions[other].isChecked()
                assert action.text().endswith("Abrir painel" if en else "Open panel")
                assert app.readSetting("tracoguia", "language", "") == other
                i18n.set_language(source)
                LanguageSettings()
                assert i18n.current() == other
                a.tabs.setCurrentIndex(0)
                a._apply()
                doc.waitForDone()
                assert a.tabs.widget(0).horizontalScrollBar().maximum() == 0
                assert layers.lookup(doc)[0].uniqueId() == guide.uniqueId()
                assert [n.name() for n in doc.rootNode().childNodes()] == names
                assert bytes(ink.pixelData(5, 10, 1, 1)) == pixel
                assert guide.opacity() == round(48 * 255 / 100)
                a.hide_button.click()
                assert not guide.visible() and not a.save_action.isEnabled()
                a.hide_button.click()
                assert guide.visible() and a.save_action.isEnabled()
                filename = str((path / (source + ".kra")).resolve())
                assert doc.saveAs(filename)
                doc.waitForDone()
                a._doc = lambda: None
                doc.close()
                doc = app.openDocument(filename)
                doc.waitForDone()
                guide, state = layers.lookup(doc)
                assert state["config"]["top"] == 2 and layers.ink_name(doc) in names
                assert [n.name() for n in doc.rootNode().childNodes()] == names
                a._doc = lambda: doc
                a._sync()
                assert not doc.modified()
                a.language_actions[source].trigger()
                b.language_actions[other].trigger()
                assert not doc.modified()
                a.top.setCurrentIndex(4)
                doc.waitForDone()
                assert layers.lookup(doc)[1]["config"]["top"] == 4
                a.save_action.trigger()
                assert len(layers.scene_group(doc).childNodes()) == 1
                a._doc = lambda: None
                doc.setModified(False)
                doc.close()
                doc = None
                a._sync()
                check_libraries(path / source, source, other)
                log("PASS KRA", source, "→", other, "camadas, pintura, abas, opacidade e bibliotecas")
    finally:
        a._doc = lambda: None
        for panel in (a, b):
            panel.timer.stop()
            panel.sync.stop()
            panel.hide()
            panel.deleteLater()
        if doc:
            doc.setModified(False)
            doc.close()
        app.writeSetting("tracoguia", "language", saved)
        i18n.set_language(before)


def check_libraries(folder, source, other):
    # Nomes escolhidos pelo artista podem coincidir com um texto do catálogo.
    i18n.set_language(source)
    models = Library(folder / "m")
    poses = PoseLibrary(folder / "p")
    model = scene3d.model(guides.default())
    models.save("Cintura", model)
    poses.save("De joelhos", model)
    i18n.set_language(other)
    e = PoseEditor(guides.default())
    en = other == "en"
    assert e.mode.itemText(2) == ("Realistic" if en else "Realista")
    assert e.presets.itemText(7) == ("Hands and knees" if en else "Quatro apoios")
    e.mode.setCurrentIndex(2)
    e.load_pose(7)
    assert e.board.realistic and e.joint.currentText() == ("Chest" if en else "Tórax")
    assert e.board.pin_hands and e.board.pin_feet
    lib = LibraryDialog(e, models)
    assert lib.entries.item(0).text() == "Cintura"
    assert lib.save_btn.text() == ("Save copy" if en else "Salvar cópia")
    assert lib.selection
    lib.reject()
    saved = PoseDialog(e, poses)
    assert saved.entries.item(0).text() == "De joelhos"
    assert saved.save_btn.text() == ("Save pose" if en else "Salvar pose")
    assert saved.selection
    saved.reject()
    e.reject()
