"""Controles do painel. As pinceladas são feitas diretamente na tela nativa do Krita."""
from functools import partial

from krita import DockWidget, Krita, ManagedColor
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QImage
from PyQt5.QtWidgets import (
    QActionGroup, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMenu, QPushButton, QScrollArea, QSizePolicy,
    QSlider, QVBoxLayout, QWidget,
)

from .i18n import tr
from . import clothes, guides, i18n, layers, rig, rig3d, scene3d
from .language import settings
from .controls import ToolButton
from .editor import PoseEditor
from .sections import Section, primary, tabs
from .references import ReferenceTab

COLORS = [("Vinho", "#522939"), ("Marinho", "#30415e"), ("Vermelho", "#b34c39"),
          ("Dourado", "#e0a049"), ("Loiro", "#f9dfa1")]
LESSON_STEPS = (
    ("Enquadramento", "Em Meu traço, marque a cabeça grande à esquerda e as três menores ao fundo. O círculo de baixo é o joelho."),
    ("Primeiro plano", "Esboce o perfil olhando para cima. Curve o ombro e deixe o joelho entrar pela borda de baixo."),
    ("Gesto do cajado", "Marque o cajado inclinado. Use uma mão para segurá-lo e aproxime a outra do queixo."),
    ("Figura central", "Incline a cabeça para o perfil à esquerda. Desenhe o arco dos ombros e leve as mãos à cintura."),
    ("Braços cruzados", "Cruze dois volumes na frente do peito. Depois esconda Guias da cena nas Camadas para ver seu desenho."),
)
MODES = [("Sem", "no"), ("Básica", "simple"), ("Estabilizador", "stabilizer")]


class _PanelText:
    """Somente rótulos fixos. Nunca traduz nomes, dados ou caminhos do artista."""
    def __init__(self):
        self._bindings = []

    def bind(self, setter, source, suffix=""):
        self._bindings.append((setter, source, suffix))
        setter(tr(source) + suffix)

    def refresh(self):
        for setter, source, suffix in self._bindings:
            setter(tr(source) + suffix)

    def label(self, source):
        label = QLabel()
        self.bind(label.setText, source)
        return label

    def tab(self, tabs, widget, source):
        index = tabs.addTab(widget, "")
        self.bind(partial(tabs.setTabText, index), source)

    def options(self, combo, sources):
        for index, source in enumerate(sources):
            combo.addItem("")
            self.bind(partial(combo.setItemText, index), source)

    def row(self, layout, *items):
        line = QHBoxLayout()
        line.setSpacing(5)
        for item in items:
            if isinstance(item, str):
                item = self.label(item)
            line.addWidget(item)
        layout.addLayout(line)

    def button(self, label, callback, tip=""):
        result = QPushButton()
        self.bind(result.setText, label)
        result.setMinimumHeight(27)
        # Evita larguras mínimas excessivas do estilo Windows em painéis estreitos.
        result.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        result.setMinimumWidth(max(result.fontMetrics().horizontalAdvance(t) for t in i18n.variants(label)) + 10)
        self.bind(result.setToolTip, tip)
        result.clicked.connect(lambda checked=False: callback())
        return result

    def slider(self, name, low, high, value):
        s = QSlider(Qt.Horizontal)
        s.setRange(low, high)
        s.setValue(value)
        s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        s.setMinimumWidth(45)
        self.bind(s.setAccessibleName, name)
        return s


def new_document():
    app = Krita.instance()
    w, h = rig.WIDTH * 3, rig.HEIGHT * 3
    doc = app.createDocument(w, h, tr("Estudo de pose"), "RGBA", "U8", "", 144.0)
    if not doc:
        raise ValueError(tr("Não foi possível criar o estudo."))
    paper = doc.rootNode().childNodes()[0]
    paper.setName(tr("Papel"))
    image = QImage(w, h, QImage.Format_ARGB32)
    image.fill(QColor("#fffdf9"))
    paper.setPixelData(image.constBits().asstring(w * h * 4), 0, 0, w, h)
    paper.setLocked(True)
    return doc


class StudyDock(DockWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Traço Guia")
        self._loading = False
        self.points = rig3d.preset()
        self.yaw, self.pitch = 0, 0
        self.floor_level, self.show_floor = None, True
        self.pin_feet = rig._SIDES
        self.pin_hands, self.table, self.show_table = (), None, True
        self.frame = self.scene = None
        self.legacy = False
        self._first_study = True
        self._realistic = False
        self._limit_ankles = False
        self._target = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(170)
        self.timer.timeout.connect(self._apply)
        self.sync = QTimer(self)
        self.sync.setSingleShot(True)
        self.sync.timeout.connect(self._sync)
        self.tabs = tabs("Traço Guia")
        self.tabs.setMinimumWidth(227)
        self.ui = _PanelText()
        button, slider, row = self.ui.button, self.ui.slider, self.ui.row
        self.setWidget(self.tabs)
        box = self._page("Guias")
        self.new_button = button("Novo estudo", self.start, "Abrir uma tela de corpo inteiro de 1800 × 2520 px.")
        self.attach = button("Usar tela", self._attach, "Cria a guia e uma camada de pintura sobre o desenho atual.")
        self.edit_button = button("Editar pose 3D…", self.edit_pose, "Arraste os pontos no editor. Aplique quando estiver satisfeito.")
        for btn in (self.new_button, self.attach, self.edit_button):
            btn.setMinimumHeight(34)
        self.more = ToolButton("more", "")
        self.ui.bind(self.more.caption, "Mais opções e idioma")
        self.more.setPopupMode(ToolButton.InstantPopup)
        self.options = QMenu(self.more)
        self.more.setMenu(self.options)
        self.new_action = self.options.addAction(tr("Novo estudo"), self.start)
        self.ui.bind(self.new_action.setText, "Novo estudo")
        self.prepare_action = self.options.addAction(tr("Editar pose 3D…"), self.edit_pose)
        self.save_action = self.options.addAction(tr("Guardar pose em camada"), self._save_pose)
        self.ui.bind(self.save_action.setToolTip, "Cria uma cópia 2D independente para mover com a ferramenta Transformar.")
        self.options.addSeparator()
        self.language_actions = {}
        group = QActionGroup(self.options)
        for code, caption in i18n.LANGUAGES:
            language = self.options.addAction(caption)
            language.setActionGroup(group)
            language.setCheckable(True)
            language.setChecked(code == i18n.current())
            language.triggered.connect(lambda checked, key=code: settings.choose(key))
            self.language_actions[code] = language
        row(box, self.new_button, self.edit_button, self.more)
        box.addWidget(self.attach)
        self.hint = self._message(box)
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setMinimumHeight(0)
        self.lesson = QWidget()
        lesson = QVBoxLayout(self.lesson)
        lesson.setContentsMargins(0, 4, 0, 5)
        lesson.setSpacing(6)
        self.lesson_title = QLabel()
        self.lesson_title.setWordWrap(True)
        lesson.addWidget(self.lesson_title)
        self.lesson_text = QLabel()
        self.lesson_text.setWordWrap(True)
        self.lesson_text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        lesson.addWidget(self.lesson_text)
        self.back = button("Anterior", lambda: self.step(-1))
        self.forward = button("Próxima", lambda: self.step(1))
        primary(self.forward)
        row(lesson, self.back, self.forward)
        self.lesson.hide()
        box.addWidget(self.lesson)
        self.hide_button = ToolButton("eye", tr("Ocultar guia"), self._toggle)
        self.opacity_row = QWidget()
        opacity = QVBoxLayout(self.opacity_row)
        opacity.setContentsMargins(0, 0, 0, 0)
        self.alpha = slider("Opacidade da guia", 10, 100, 65)
        self.alpha_label = QLabel("65%")
        self.alpha_label.setMinimumWidth(36)
        row(opacity, "Opacidade", self.alpha, self.alpha_label, self.hide_button)
        box.addWidget(self.opacity_row)
        self.full = QWidget()
        body = QVBoxLayout(self.full)
        body.setContentsMargins(0, 3, 0, 0)
        body.setSpacing(5)
        group = []
        self.quick = QComboBox()
        self.ui.bind(self.quick.setAccessibleName, "Traços-guia visíveis")
        self.ui.options(self.quick, ["Corpo inteiro", "Estrutura simples", "Só roupa", "Partes escolhidas"])
        self.quick.activated[int].connect(self._quick)
        self.quick.setMinimumHeight(27)
        self.quick.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        body.addWidget(self.quick)
        self.expand = Section(body, "Traços-guia", group)
        parts = self.expand.box
        self.checks = {}
        self.parts_widget = QWidget()
        checks = QVBoxLayout(self.parts_widget)
        checks.setContentsMargins(2, 0, 0, 1)
        checks.setSpacing(3)
        for key, title in guides.PARTS.items():
            cb = QCheckBox()
            self.ui.bind(cb.setAccessibleName, title)
            cb.setMinimumHeight(23)
            cb.setChecked(key in guides.BODY)
            cb.toggled.connect(self._change)
            self.checks[key] = cb
        for key in ("skeleton", "head", "torso"):
            self.ui.bind(self.checks[key].setText, guides.PARTS[key])
            checks.addWidget(self.checks[key])
        for limb, title in (("arm", "Braços"), ("leg", "Pernas")):
            pair = QHBoxLayout()
            pair.setSpacing(6)
            pair.addWidget(self.ui.label(title), 1)
            for side, name in (("l_", "Esq."), ("r_", "Dir.")):
                cb = self.checks[side + limb]
                self.ui.bind(cb.setText, name)
                self.ui.bind(cb.setToolTip, guides.PARTS[side + limb])
                pair.addWidget(cb)
            checks.addLayout(pair)
        for key in ("floor", "table"):
            self.ui.bind(self.checks[key].setText, guides.PARTS[key])
        checks.addWidget(self.checks["floor"])
        checks.addWidget(self.checks["table"])
        self.checks["table"].hide()
        parts.addWidget(self.parts_widget)
        self.outfit = Section(body, "Roupa", group)
        self.top = QComboBox()
        self.bottom = QComboBox()
        for name, widget, options in (("Superior ou peça única", self.top, clothes.TOPS),
                                       ("Inferior", self.bottom, clothes.BOTTOMS)):
            first = "Superior · sem guia" if widget is self.top else "Inferior · sem guia"
            self.ui.options(widget, (first, *options[1:]))
            self.ui.bind(widget.setAccessibleName, name)
            widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            widget.setMinimumHeight(27)
            widget.currentIndexChanged.connect(self._change)
            self.outfit.box.addWidget(widget)
        box.addWidget(self.full)
        self.old = QWidget()
        old = QVBoxLayout(self.old)
        old.setContentsMargins(0, 6, 0, 0)
        old.addWidget(self.ui.label("<b>Estudo de busto</b>"))
        self.angle = slider("Braço", 5, 150, 103)
        self.angle_label = QLabel("103°")
        row(old, "Braço", self.angle, self.angle_label)
        self.strap = QCheckBox()
        self.mirror = QCheckBox()
        self.ui.bind(self.strap.setText, "Alça do maiô")
        self.ui.bind(self.mirror.setText, "Espelhar")
        old.addWidget(self.strap)
        old.addWidget(self.mirror)
        for toggle in (self.mirror, self.strap):
            toggle.toggled.connect(self._change)
        self.angle.valueChanged.connect(self._change)
        self.old.hide()
        box.addWidget(self.old)
        box.addStretch()
        box = self._page("Pincel")
        box.addWidget(self.ui.label("Cor do traço"))
        self.chips = []
        for name, hexcode in COLORS:
            chip = button("", partial(self.pick, QColor(hexcode)))
            self.ui.bind(chip.setAccessibleName, name)
            self.ui.bind(chip.setToolTip, name, suffix="  " + hexcode.upper())
            chip.setMinimumWidth(20)
            chip.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            chip.setStyleSheet("QPushButton {background:%s;border:1px solid rgba(127,127,127,90);"
                              "border-radius:5px;} QPushButton:hover {border:2px solid palette(text);}" % hexcode)
            self.chips.append(chip)
        row(box, *self.chips)
        box.addWidget(self.ui.label("Suavização do pincel"))
        self.smooth = [button(label, partial(self.brush, cmd, label),
                              "Selecionar o pincel à mão livre e aplicar suavização no Krita.")
                       for label, cmd in MODES]
        mode_row = QHBoxLayout()
        mode_row.setSpacing(4)
        for b, weight in zip(self.smooth, [2, 3, 5]):
            mode_row.addWidget(b, weight)
        box.addLayout(mode_row)
        self.brush_info = self._message(box)
        self.ui.bind(self.brush_info.setText, "Experimente a mesma curva com Básica e Estabilizador.")
        box.addStretch()
        self.refs = ReferenceTab()
        self.refs.picked.connect(self.pick)
        self.ui.tab(self.tabs, self.refs, "Referências")
        self.alpha.valueChanged.connect(self._change)
        settings.changed.connect(self._retranslate)
        self.sync.start(0)

    def _retranslate(self):
        # Reescrever apenas os rótulos, sem recriar os controles, recarregar
        # o documento ou perder uma mudança de opacidade ainda pendente.
        self.language_actions[i18n.current()].setChecked(True)
        self.ui.refresh()
        self.expand.refresh_title()
        self.outfit.refresh_title()
        self.refs.retranslate()
        self._read_controls()
        self._button_titles()
        doc = self._doc()
        found = layers.lookup(doc)
        if found and self._target == found[1]["id"]:
            self._visibility_label(found[0].visible())
            self._tip(found[0].visible())
        else:
            self._empty_hint(doc)

    def _page(self, name):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFrameShape(QScrollArea.NoFrame)
        self.ui.tab(self.tabs, area, name)
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(7, 8, 7, 8)
        box.setSpacing(7)
        area.setWidget(page)
        return box

    def _message(self, box):
        label = QLabel()
        label.setWordWrap(True)
        label.setMinimumHeight(38)
        label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Minimum)
        box.addWidget(label)
        return label

    def _quick(self, index):
        if index == 3:
            self.expand.setChecked(True)
            self._read_controls()
            return
        self.expand.setChecked(False)
        keys = (guides.BODY, ["skeleton"], [])[index]
        if index == 2 and not (self.top.currentIndex() or self.bottom.currentIndex()):
            self.outfit.setChecked(True)
        self._loading = True
        try:
            for key, cb in self.checks.items():
                cb.setChecked(key in keys)
        finally:
            self._loading = False
        self._change()

    def edit_pose(self):
        if self.timer.isActive():
            self._apply()
        if self.legacy:
            return
        target = self._target
        dialog = PoseEditor(self._values()[0], self)
        try:
            if self._realistic:
                dialog.mode.setCurrentIndex(2)
            dialog.ankle_check.setChecked(self._limit_ankles)
            if dialog.exec_() == QDialog.Accepted and target == self._target:
                self._realistic = dialog.board.realistic
                self._limit_ankles = dialog.board.limit_ankles
                self._loading = True
                try:
                    self._load(dialog.board.config())
                    self._read_controls()
                finally:
                    self._loading = False
                if target:
                    if self._apply():
                        doc = self._doc()
                        found = layers.lookup(doc)
                        if found and not found[0].visible() and layers.scene_group(doc):
                            self._toggle()
                else:
                    self.full.show()
                    self.hint.setText(tr("Pose pronta. Crie um estudo ou use a tela atual."))
        finally:
            dialog.deleteLater()

    def canvasChanged(self, canvas):
        if hasattr(self, "sync"):
            self.timer.stop()
            self.sync.start(0)

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "sync"):
            self.sync.start(0)

    def _view(self):
        canvas = self.canvas()
        return canvas.view() if canvas else None

    def _doc(self):
        view = self._view()
        return view.document() if view else None

    def _values(self):
        if self.legacy:
            c = dict(angle=self.angle.value(), strap=self.strap.isChecked(), mirror=self.mirror.isChecked())
        else:
            c = dict(points=self.points, parts=[k for k, cb in self.checks.items() if cb.isChecked()],
                     top=self.top.currentIndex(), bottom=self.bottom.currentIndex())
            if self.yaw is not None:
                c.update(yaw=self.yaw, pitch=self.pitch)
                if self.floor_level is not None:
                    c["floor_level"] = self.floor_level
                if self.frame is not None:
                    c["frame"] = self.frame
                if self.pin_hands:
                    c["pin_hands"] = list(self.pin_hands)
                if self.table is not None:
                    c["table"] = self.table
                    if not self.show_table:
                        c["show_table"] = False
                rig3d.write_feet(c, self.pin_feet)
                if not self.show_floor:
                    c["show_floor"] = False
                if self.scene is not None:
                    c["scene"] = scene3d.sync(self.scene, c)
        return c, self.alpha.value()

    def _read_controls(self):
        config, opacity = self._values()
        self.alpha_label.setText("%d%%" % opacity)
        if self.legacy:
            self.angle_label.setText("%d°" % config["angle"])
        else:
            parts = config["parts"]
            preset = 0 if parts == guides.BODY else 1 if parts == ["skeleton"] else 2 if not parts else 3
            self.quick.setCurrentIndex(3 if self.expand.isChecked() else preset)
            self.expand.setVisible(self.quick.currentIndex() == 3)
            self.bottom.setVisible(config["top"] not in guides.ONE_PIECE)
            self.expand.summary(tr("1 parte") if len(parts) == 1 else tr("%d partes") % len(parts))
            clothes = []
            if config["top"]:
                clothes.append(self.top.currentText())
            if config["bottom"] and config["top"] not in guides.ONE_PIECE:
                clothes.append(self.bottom.currentText())
            self.outfit.summary(tr("2 peças") if len(clothes) == 2 else (clothes[0] if clothes else tr("Nenhuma")))

    def _button_titles(self):
        multi = self.scene and len(self.scene["models"]) > 1
        self.edit_button.setText(tr("Editar cena 3D…") if multi else tr("Editar pose 3D…"))
        self.prepare_action.setText(self.edit_button.text())
        self.save_action.setText(tr("Guardar cena em camada") if multi else tr("Guardar pose em camada"))

    def _load(self, c):
        self.legacy = "angle" in c
        self.scene = c.get("scene")
        self._button_titles()
        self.old.setVisible(self.legacy)
        self.full.setVisible(not self.legacy)
        self.edit_button.setVisible(bool(self._target) and not self.legacy)
        if self.legacy:
            self.angle.setValue(c["angle"])
            self.strap.setChecked(c["strap"])
            self.mirror.setChecked(c["mirror"])
        else:
            self.points = c["points"]
            self.yaw, self.pitch = c.get("yaw"), c.get("pitch")
            self.floor_level, self.show_floor = c.get("floor_level"), c.get("show_floor", True)
            self.pin_feet = rig3d.read_feet(c)
            self.pin_hands = tuple(c.get("pin_hands", ()))
            self.table, self.show_table = c.get("table"), c.get("show_table", True)
            self.checks["table"].setVisible(self.table is not None)
            self.frame = c.get("frame")
            self.checks["floor"].setVisible(self.yaw is not None)
            for key, cb in self.checks.items():
                cb.setChecked(key in c["parts"])
            self.top.setCurrentIndex(c["top"])
            self.bottom.setCurrentIndex(c["bottom"])

    def _sync(self):
        doc = self._doc()
        found = layers.lookup(doc)
        self._had_document = self._target is not None
        self._target = None
        self._loading = True
        try:
            self.attach.setVisible(bool(doc) and not found)
            self.attach.setEnabled(bool(doc))
            self.new_button.setVisible(not found)
            self.new_action.setVisible(bool(found) and "angle" not in found[1]["config"])
            self.prepare_action.setVisible(not found)
            self.save_action.setVisible(bool(found))
            self.new_button.setStyleSheet("")
            self.edit_button.setStyleSheet("")
            primary(self.edit_button if found else self.new_button)
            for widget in self.smooth + self.chips:
                widget.setEnabled(bool(doc))
            if found:
                node, state = found
                self._target = state["id"]
                self._load(state["config"])
                self.new_button.setVisible(self.legacy)
                if self.legacy:
                    primary(self.new_button)
                self.alpha.setValue(round(node.opacity() * 100 / 255))
                self._visibility_label(node.visible())
                self._tip(node.visible())
                if self._first_study:
                    self._first_study = False
                    self.show()
                    self.raise_()
            else:
                if self.legacy or (self.scene and self._had_document):
                    self._load(guides.default())
                self.edit_button.hide()
                self.full.hide()
                self._button_titles()
                self._visibility_label(True)
                self._empty_hint(doc)
            self._read_controls()
        finally:
            self._loading = False

    def _empty_hint(self, doc):
        self.hint.setText(tr("Use a tela atual ou abra um novo estudo.") if doc else
                          tr("Comece por Novo estudo para desenhar sobre uma guia."))

    def _visibility_label(self, shown):
        self.save_action.setEnabled(shown)
        self.opacity_row.setVisible(bool(self._target))
        self.alpha.setEnabled(shown)
        self.alpha_label.setEnabled(shown)
        doc = self._doc()
        scene = self._target and layers.scene_group(doc)
        self.hide_button.set_glyph("eye" if shown else "eye-off")
        self.hide_button.caption((tr("Ocultar pose 3D") if shown else tr("Mostrar pose 3D")) if scene
                                 else (tr("Ocultar guia") if shown else tr("Mostrar guia")))
        items = layers.lesson_layers(doc) if scene and not shown else []
        self.lesson.setVisible(bool(items))
        self.hint.setVisible(not items)
        if items:
            self._show_step(self._step_number(items))

    @staticmethod
    def _step_number(items):
        return max((i for i, node in enumerate(items) if node.visible()), default=0)

    def _show_step(self, index):
        title, text = LESSON_STEPS[index]
        self.lesson_title.setText(tr("<b>%d de %d · %s</b>") % (index + 1, len(LESSON_STEPS), tr(title)))
        self.lesson_text.setText(tr(text))
        self.back.setEnabled(index > 0)
        self.forward.setEnabled(index + 1 < len(LESSON_STEPS))

    def step(self, delta):
        doc = self._doc()
        found = layers.lookup(doc)
        items = layers.lesson_layers(doc)
        if not items or not found or found[1]["id"] != self._target:
            self._sync()
            return
        index = max(0, min(len(items) - 1, self._step_number(items) + delta))
        for i, node in enumerate(items):
            if node.visible() != (i <= index):
                node.setVisible(i <= index)
        doc.setModified(True)
        doc.refreshProjection()
        self._show_step(index)

    def _tip(self, shown):
        c, _ = self._values()
        if not shown:
            text = (tr("Mova a cópia 2D com Ctrl+T. No editor, use Ferramentas → + Adicionar para incluir outra figura.")
                    if layers.scene_group(self._doc()) else tr("Clique no olho para mostrar a guia."))
        elif self.legacy:
            text = tr("Para usar o corpo inteiro, clique em Novo estudo.")
        elif self.scene and len(self.scene["models"]) > 1:
            selected = self.scene["models"][self.scene["active"]]["name"]
            text = tr("Traços e roupa para %s. Selecione outro em Editar cena 3D.") % selected
        elif not c["parts"] and not (c["top"] or c["bottom"]):
            text = tr("Abra Roupa e escolha o molde.")
        elif c["top"] or c["bottom"]:
            text = tr("Em verde, as linhas da roupa. Escolha Só roupa para ocultar o corpo.")
        else:
            text = tr("Desenhe na camada %s.") % layers.ink_name(self._doc())
        self.hint.setText(text)

    def _change(self):
        if self._loading:
            return
        self._read_controls()
        if self._target:
            if isinstance(self.sender(), QSlider):
                self.timer.start()
            else:
                self._apply()

    def _apply(self):
        self.timer.stop()
        doc = self._doc()
        found = layers.lookup(doc)
        if not found or self._target != found[1]["id"]:
            self._sync()
            return
        try:
            layers.update(doc, *self._values())
            self._visibility_label(found[0].visible())
            self._tip(found[0].visible())
            return True
        except (ValueError, RuntimeError) as exc:
            self._sync()
            self.hint.setText(str(exc))

    def _save_pose(self):
        if self.timer.isActive():
            self._apply()
        doc = self._doc()
        found = layers.lookup(doc)
        if not found or found[1]["id"] != self._target:
            self._sync()
            return
        try:
            node = layers.save_pose(doc)
            self._visibility_label(False)
            self.expand.setChecked(False)
            self.hint.show()
            self.hint.setText(tr("%s em %s. Use Ctrl+T para mover ou redimensionar. "
                                 "No editor, use Ferramentas → + Adicionar para incluir outra figura.")
                              % (node.name(), node.parentNode().name()))
        except (ValueError, RuntimeError) as exc:
            self.hint.setText(str(exc))

    def _toggle(self):
        doc = self._doc()
        found = layers.lookup(doc)
        if not found:
            self._sync()
            return
        visible = not found[0].visible()
        layers.visibility(doc, visible)
        self._visibility_label(visible)
        self._tip(visible)

    def _attach(self):
        try:
            self.timer.stop()
            doc = self._doc()
            if doc:
                layers.attach(doc, *self._values())
            self._sync()
        except (ValueError, RuntimeError) as exc:
            self.hint.setText(str(exc))

    def start(self):
        self.timer.stop()
        app = Krita.instance()
        window = app.activeWindow()
        if not window:
            return
        try:
            doc = new_document()
            config, opacity = self._values()
            _, ink = layers.attach(doc, guides.default() if self.legacy else config, opacity)
            view = window.addView(doc)
            window.showView(view)
            doc.setActiveNode(ink)
            self.sync.start(0)
            view.setBrushSize(6.0)
            view.setEraserMode(False)
            self.tabs.setCurrentIndex(0)
            self.show()
            self.raise_()
        except (RuntimeError, ValueError) as exc:
            self.hint.setText(str(exc))

    def pick(self, color):
        view = self._view()
        if not view:
            self.refs.message("Abra um desenho para aplicar a cor.")
            return
        view.setForeGroundColor(ManagedColor.fromQColor(color, view.canvas()))
        self.brush_info.setText(tr("Cor do pincel  ") + color.name().upper())

    def brush(self, mode, label):
        if not self._view():
            return
        app = Krita.instance()
        for name in ("KritaShape/KisToolBrush", "set_" + mode + "_brush_smoothing"):
            action = app.action(name)
            if not action or not action.isEnabled():
                self.brush_info.setText(tr("Escolha o modo em Opções da ferramenta → Suavização."))
                return
            action.trigger()
        self.brush_info.setText(tr("Estabilizador aplicado. É normal o traço seguir um pouco atrás da caneta.")
                          if mode == "stabilizer" else tr("Suavização aplicada • ") + tr(label))
