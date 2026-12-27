"""Traço Guia • Krita 5.3 / PyQt5."""
from krita import DockWidgetFactory, DockWidgetFactoryBase, Extension, Krita
from .i18n import tr
from .language import PANEL_ACTION, settings
from .panel import StudyDock


class OpenPanel(Extension):
    def setup(self):
        pass

    def createActions(self, window):
        action = window.createAction("tracoguia_painel", tr(PANEL_ACTION), "tools/scripts")
        settings.bind_action(action)
        action.triggered.connect(self.reveal)

    @staticmethod
    def reveal():
        # O objeto Window entregue a createActions é temporário.
        window = Krita.instance().activeWindow()
        if not window:
            return
        for dock in window.dockers():
            if dock.objectName() == "tracoguia":
                dock.show()
                dock.raise_()
                break


app = Krita.instance()
app.addDockWidgetFactory(DockWidgetFactory(
    "tracoguia", DockWidgetFactoryBase.DockPosition.DockLeft, StudyDock))
app.addExtension(OpenPanel(app))
