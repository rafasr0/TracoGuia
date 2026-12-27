"""Controles do painel. As pinceladas são feitas diretamente na tela nativa do Krita."""
from functools import partial

from krita import DockWidget, Krita, ManagedColor
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QImage
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QSlider, QVBoxLayout, QWidget,
)

from . import clothes, guides, layers, rig, rig3d, scene3d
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


def row(layout, *items):
    line = QHBoxLayout()
    line.setSpacing(5)
    for item in items:
        if isinstance(item, str):
            item = QLabel(item)
        line.addWidget(item)
    layout.addLayout(line)


def button(label, callback, tip=""):
    result = QPushButton(label)
    result.setMinimumHeight(27)
    # Evita larguras mínimas excessivas do estilo Windows em painéis estreitos.
    result.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    result.setMinimumWidth(result.fontMetrics().horizontalAdvance(label) + 10)
    result.setToolTip(tip)
    result.clicked.connect(lambda checked=False: callback())
    return result


def slider(name, low, high, value):
    s = QSlider(Qt.Horizontal)
    s.setRange(low, high)
    s.setValue(value)
    s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    s.setMinimumWidth(45)
    s.setAccessibleName(name)
    return s


def new_document():
    app = Krita.instance()
    w, h = rig.WIDTH * 3, rig.HEIGHT * 3
    doc = app.createDocument(w, h, "Estudo de pose", "RGBA", "U8", "", 144.0)
    if not doc:
        raise ValueError("Não foi possível criar o estudo.")
    paper = doc.rootNode().childNodes()[0]
    paper.setName("Papel")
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
        self.setWidget(self.tabs)
        box = self._page("Guias")
        self.new_button = button("Novo estudo", self.start, "Abrir uma tela de corpo inteiro de 1800 × 2520 px.")
        self.attach = button("Usar tela", self._attach, "Cria a guia e uma camada de pintura sobre o desenho atual.")
        row(box, self.new_button, self.attach)
        self.edit_button = button("Editar pose 3D…", self.edit_pose, "Arraste os pontos no editor. Aplique quando estiver satisfeito.")
        self.edit_button.setMinimumHeight(34)
        box.addWidget(self.edit_button)
        self.hint = self._message(box)
        self.hint.setTextFormat(Qt.PlainText)
        self.hint.setStyleSheet("QLabel { padding: 4px 7px; border-left: 3px solid #349589;"
                               " background: rgba(48,150,133,18); }")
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
        self.hide_button = button("Ocultar guia", self._toggle, "Ocultar ou mostrar apenas a camada de construção.")
        self.opacity_row = QWidget()
        opacity = QVBoxLayout(self.opacity_row)
        opacity.setContentsMargins(0, 0, 0, 0)
        self.alpha = slider("Opacidade da guia", 10, 100, 65)
        self.alpha_label = QLabel("65%")
        self.alpha_label.setMinimumWidth(36)
        row(opacity, "Opacidade", self.alpha, self.alpha_label)
        box.addWidget(self.opacity_row)
        box.addWidget(self.hide_button)
        self.full = QWidget()
        body = QVBoxLayout(self.full)
        body.setContentsMargins(0, 3, 0, 0)
        body.setSpacing(5)
        group = []
        self.quick = QComboBox()
        self.quick.setAccessibleName("Traços-guia visíveis")
        self.quick.addItems(["Corpo inteiro", "Estrutura simples", "Só roupa", "Partes escolhidas"])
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
            cb = QCheckBox(title)
            cb.setAccessibleName(title)
            cb.setMinimumHeight(23)
            cb.setChecked(key in guides.BODY)
            cb.toggled.connect(self._change)
            self.checks[key] = cb
        for key in ("skeleton", "head", "torso"):
            checks.addWidget(self.checks[key])
        for limb, title in (("arm", "Braços"), ("leg", "Pernas")):
            pair = QHBoxLayout()
            pair.setSpacing(6)
            pair.addWidget(QLabel(title), 1)
            for side, name in (("l_", "Esq."), ("r_", "Dir.")):
                cb = self.checks[side + limb]
                cb.setText(name)
                cb.setToolTip(cb.accessibleName())
                pair.addWidget(cb)
            checks.addLayout(pair)
        checks.addWidget(self.checks["floor"])
        checks.addWidget(self.checks["table"])
        self.checks["table"].hide()
        parts.addWidget(self.parts_widget)
        self.save_button = button("Guardar pose em camada", self._save_pose,
                                  "Cria uma cópia 2D independente para mover com a ferramenta Transformar.")
        parts.addWidget(self.save_button)
        self.outfit = Section(body, "Roupa", group)
        self.top = QComboBox()
        self.bottom = QComboBox()
        for name, widget, options in (("Superior ou peça única", self.top, clothes.TOPS),
                                       ("Inferior", self.bottom, clothes.BOTTOMS)):
            widget.addItems(options)
            widget.setItemText(0, name + " · sem guia")
            widget.setAccessibleName(name)
            widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            widget.setMinimumHeight(27)
            widget.currentIndexChanged.connect(self._change)
            self.outfit.box.addWidget(widget)
        self.top.setItemText(0, "Superior · sem guia")
        box.addWidget(self.full)
        self.old = QWidget()
        old = QVBoxLayout(self.old)
        old.setContentsMargins(0, 6, 0, 0)
        old.addWidget(QLabel("<b>Estudo de busto</b>"))
        self.angle = slider("Braço", 5, 150, 103)
        self.angle_label = QLabel("103°")
        row(old, "Braço", self.angle, self.angle_label)
        self.strap = QCheckBox("Alça do maiô")
        self.mirror = QCheckBox("Espelhar")
        old.addWidget(self.strap)
        old.addWidget(self.mirror)
        for toggle in (self.mirror, self.strap):
            toggle.toggled.connect(self._change)
        self.angle.valueChanged.connect(self._change)
        self.old.hide()
        box.addWidget(self.old)
        box.addStretch()
        box = self._page("Pincel")
        box.addWidget(QLabel("Cor do traço"))
        self.chips = []
        for name, hexcode in COLORS:
            chip = button("", partial(self.pick, QColor(hexcode)), name + "  " + hexcode.upper())
            chip.setAccessibleName(name)
            chip.setMinimumWidth(20)
            chip.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            chip.setStyleSheet("QPushButton {background:%s;border:1px solid rgba(127,127,127,90);"
                              "border-radius:5px;} QPushButton:hover {border:2px solid palette(text);}" % hexcode)
            self.chips.append(chip)
        row(box, *self.chips)
        box.addWidget(QLabel("Suavização do pincel"))
        self.smooth = [button(label, partial(self.brush, cmd, label),
                              "Selecionar o pincel à mão livre e aplicar suavização no Krita.")
                       for label, cmd in MODES]
        mode_row = QHBoxLayout()
        mode_row.setSpacing(4)
        for b, weight in zip(self.smooth, [2, 3, 5]):
            mode_row.addWidget(b, weight)
        box.addLayout(mode_row)
        self.brush_info = self._message(box)
        self.brush_info.setText("Experimente a mesma curva com Básica e Estabilizador.")
        box.addStretch()
        self.refs = ReferenceTab()
        self.refs.picked.connect(self.pick)
        self.tabs.addTab(self.refs, "Referências")
        self.alpha.valueChanged.connect(self._change)
        self.sync.start(0)

    def _page(self, name):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFrameShape(QScrollArea.NoFrame)
        self.tabs.addTab(area, name)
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
                dialog.mode.setCurrentText("Realista")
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
                    self.hint.setText("Pose pronta. Crie um estudo ou use a tela atual.")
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
            self.quick.setCurrentIndex(0 if parts == guides.BODY else 1 if parts == ["skeleton"]
                                       else 2 if not parts else 3)
            self.bottom.setVisible(config["top"] not in guides.ONE_PIECE)
            self.expand.summary("1 parte" if len(parts) == 1 else "%d partes" % len(parts))
            clothes = []
            if config["top"]:
                clothes.append(self.top.currentText())
            if config["bottom"] and config["top"] not in guides.ONE_PIECE:
                clothes.append(self.bottom.currentText())
            self.outfit.summary("2 peças" if len(clothes) == 2 else (clothes[0] if clothes else "Nenhuma"))

    def _load(self, c):
        self.legacy = "angle" in c
        self.scene = c.get("scene")
        multi = self.scene and len(self.scene["models"]) > 1
        self.edit_button.setText("Editar cena 3D…" if multi else "Editar pose 3D…")
        self.save_button.setText("Guardar cena em camada" if multi else "Guardar pose em camada")
        self.old.setVisible(self.legacy)
        self.full.setVisible(not self.legacy)
        self.edit_button.setVisible(not self.legacy)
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
            self.hide_button.setVisible(bool(found))
            self.opacity_row.setVisible(bool(found) and found[0].visible())
            self.save_button.setVisible(bool(found))
            self.new_button.setStyleSheet("")
            self.edit_button.setStyleSheet("")
            primary(self.edit_button if found else self.new_button)
            for widget in self.smooth + self.chips:
                widget.setEnabled(bool(doc))
            if found:
                node, state = found
                self._target = state["id"]
                self._load(state["config"])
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
                self._visibility_label(True)
                self.hint.setText("Use a tela atual ou abra um novo estudo." if doc else
                                  "Comece por Novo estudo para desenhar sobre uma guia.")
            self._read_controls()
        finally:
            self._loading = False

    def _visibility_label(self, shown):
        self.save_button.setEnabled(shown)
        self.opacity_row.setVisible(bool(self._target) and shown)
        doc = self._doc()
        scene = self._target and layers.scene_group(doc)
        self.hide_button.setText(("Ocultar pose 3D" if shown else "Mostrar pose 3D") if scene
                                 else ("Ocultar guia" if shown else "Mostrar guia"))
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
        self.lesson_title.setText("<b>%d de %d · %s</b>" % (index + 1, len(LESSON_STEPS), title))
        self.lesson_text.setText(text)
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
            text = ("Mova a cópia 2D com Ctrl+T. Use + Adicionar no editor para incluir um manequim 3D."
                    if layers.scene_group(self._doc()) else "Use Mostrar guia para vê-la de novo.")
        elif self.legacy:
            text = "Para montar uma pose de corpo inteiro, clique em Novo estudo."
        elif self.scene and len(self.scene["models"]) > 1:
            selected = self.scene["models"][self.scene["active"]]["name"]
            text = "Traços e roupa para " + selected + ". Selecione outro em Editar cena 3D."
        elif not c["parts"] and not (c["top"] or c["bottom"]):
            text = "Abra Roupa e escolha o molde."
        elif c["top"] or c["bottom"]:
            text = "Em verde, as linhas da roupa. Escolha Só roupa para ocultar o corpo."
        else:
            text = "Desenhe na camada Meu traço."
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
            self.hint.setText(node.name() + " em Guias da cena. Use Ctrl+T para mover ou redimensionar. "
                              "Use + Adicionar no editor para incluir outro manequim 3D.")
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
            self.refs.status.setText("Abra um desenho para aplicar a cor.")
            return
        view.setForeGroundColor(ManagedColor.fromQColor(color, view.canvas()))
        self.brush_info.setText("Cor do pincel  " + color.name().upper())

    def brush(self, mode, label):
        if not self._view():
            return
        app = Krita.instance()
        for name in ("KritaShape/KisToolBrush", "set_" + mode + "_brush_smoothing"):
            action = app.action(name)
            if not action or not action.isEnabled():
                self.brush_info.setText("Escolha o modo em Opções da ferramenta → Suavização.")
                return
            action.trigger()
        self.brush_info.setText("Estabilizador aplicado. É normal o traço seguir um pouco atrás da caneta."
                          if mode == "stabilizer" else "Suavização aplicada • " + label)
