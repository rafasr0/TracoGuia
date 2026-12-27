"""Preferência do perfil. O painel e os comandos existem em várias janelas."""
from krita import Krita
from PyQt5.QtCore import QObject, pyqtSignal

from . import i18n


PANEL_ACTION = "Traço Guia — Abrir painel"


class LanguageSettings(QObject):
    changed = pyqtSignal()
    action_title = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        i18n.set_language(Krita.instance().readSetting("tracoguia", "language", i18n.DEFAULT))

    def bind_action(self, action):
        # PyQt conecta setText por um proxy que pode sobreviver à janela.
        # Cada comando deve desconectar só a própria atualização de idioma.
        connection = self.action_title.connect(action.setText)
        action.destroyed.connect(lambda: QObject.disconnect(connection))

    def choose(self, code):
        if code == i18n.current() or code not in dict(i18n.LANGUAGES):
            return
        Krita.instance().writeSetting("tracoguia", "language", code)
        i18n.set_language(code)
        self.action_title.emit(i18n.tr(PANEL_ACTION))
        self.changed.emit()


settings = LanguageSettings()
