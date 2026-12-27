"""Biblioteca do perfil. A prévia usa a mesma câmera do editor 3D."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QVBoxLayout,
)

from .i18n import tr
from . import collision, library, posture, scene3d
from .sections import primary


class _ShelfDialog(QDialog):
    def __init__(self, editor, storage):
        super().__init__(editor)
        self.setWindowTitle("Traço Guia  •  " + tr(self.heading))
        self.board = editor.board
        self.store = storage
        self.source = editor.board.members()[editor.board.index]
        self.pinned = bool(editor.board.pins)
        self.selection = None
        self.substitute = False
        self.records = []
        self.resize(608, 516)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)

        def title(text):
            label = QLabel(text)
            font = label.font()
            font.setBold(True)
            label.setFont(font)
            return label

        def button(text, fn):
            control = QPushButton(text)
            control.setAutoDefault(False)
            control.setMinimumHeight(31)
            control.clicked.connect(lambda checked=False: fn())
            return control

        layout.addWidget(title(tr(self.save_title)))
        save = QHBoxLayout()
        self.name_box = QLineEdit()
        self.name_box.setPlaceholderText(tr(self.name_hint))
        self.name_box.setAccessibleName(tr(self.name_hint))
        self.name_box.setMaxLength(48)
        self.name_box.setMinimumHeight(30)
        self.save_btn = button(tr(self.save_label), self.save)
        self.name_box.returnPressed.connect(self.save)
        save.addWidget(self.name_box, 1)
        save.addWidget(self.save_btn)
        layout.addLayout(save)
        self.message = QLabel()
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(self.fontMetrics().lineSpacing() * 2)
        self.message.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.message.setToolTip(str(self.store.folder))
        layout.addWidget(self.message)

        body = QHBoxLayout()
        left = QVBoxLayout()
        self.count = title("")
        left.addWidget(self.count)
        self.entries = QListWidget()
        self.entries.setAccessibleName(tr(self.heading))
        self.entries.setSpacing(2)
        self.entries.currentRowChanged.connect(self.refresh)
        left.addWidget(self.entries, 1)
        self.remove_btn = button(tr("Excluir da biblioteca…"), self.remove)
        left.addWidget(self.remove_btn)
        body.addLayout(left, 4)
        self.preview = QLabel()
        self.preview.setFixedSize(244, 288)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background: #fcfbf7; color: #526776; border-radius: 6px;")
        self.preview.setAccessibleName(tr("Prévia do manequim"))
        body.addWidget(self.preview, 0, Qt.AlignCenter)
        layout.addLayout(body, 1)
        self.options(layout)
        footer = QHBoxLayout()
        footer.addWidget(button(tr("Fechar"), self.reject))
        footer.addStretch()
        self.actions(footer, button)
        layout.addLayout(footer)
        self.reload()

    def reload(self, uid=None):
        self.entries.blockSignals(True)
        self.entries.clear()
        self.records = []
        try:
            self.records = self.store.items()
            self.message.setText(tr(self.intro))
            if self.store.skipped:
                self.message.setText(tr("%d arquivo(s) sem leitura. Mantive os originais no disco.") % self.store.skipped)
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))
        finally:
            self.entries.blockSignals(False)
        self.count.setText("%s (%d)" % (tr(self.collection), len(self.records)))
        self.entries.addItems([item["name"] for _, item in self.records])
        row = next((i for i, (key, _) in enumerate(self.records) if key == uid), 0)
        if self.records:
            self.entries.setCurrentRow(row)
        else:
            self.refresh()

    def draw_preview(self, model, angles=(-13, 7)):
        # O enquadramento local facilita reconhecer figuras de alturas diferentes.
        sample = dict(model, scale=100, x=0, y=0, z=0, turn=0)
        sample.pop("table", None)
        image = QPixmap(self.preview.size() * 2)
        image.fill(QColor("#fcfbf7"))
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            k = min(image.width() / 600, image.height() / 840) * .95
            painter.translate(image.width()/2 - 300*k, image.height()/2 - 420*k)
            painter.scale(k, k)
            scene3d.View([sample], *angles).paint(painter, [sample], True, False, True)
        finally:
            painter.end()
        image.setDevicePixelRatio(2)
        self.preview.setPixmap(image)

    def save(self):
        try:
            uid = self.store.save(self.name_box.text(), self.source)
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        self.name_box.clear()
        self.reload(uid)
        if self.entries.currentRow() >= 0:
            self.message.setText(self.saved_message())

    def remove(self):
        row = self.entries.currentRow()
        if row < 0:
            return
        uid, model = self.records[row]
        prompt = QMessageBox(self)
        prompt.setWindowTitle(tr("Excluir da biblioteca"))
        prompt.setIcon(QMessageBox.Question)
        prompt.setTextFormat(Qt.PlainText)
        prompt.setText(tr("Excluir “%s” da biblioteca deste computador?") % model["name"])
        prompt.setInformativeText(tr("As cenas que você já montou vão continuar iguais."))
        confirm = prompt.addButton(tr("Excluir"), QMessageBox.DestructiveRole)
        cancel = prompt.addButton(tr("Cancelar"), QMessageBox.RejectRole)
        prompt.setDefaultButton(cancel)
        prompt.exec_()
        if prompt.clickedButton() is confirm:
            try:
                self.store.remove(uid)
                self.reload()
            except (OSError, ValueError) as exc:
                self.message.setText(str(exc))

    def choose(self, substitute):
        if self.selection is not None:
            self.substitute = substitute
            self.accept()


class LibraryDialog(_ShelfDialog):
    heading = "Meus manequins"
    save_title = "Salvar o manequim atual"
    name_hint = "Nome do personagem"
    save_label = "Salvar cópia"
    collection = "Salvos neste computador"
    intro = "A cópia guarda corpo, roupa e pose, mesmo se você cancelar a edição da cena."

    def options(self, layout):
        self.reuse_pose = QCheckBox(tr("Usar pose salva"))
        self.reuse_pose.setToolTip(tr("Desmarque para começar em pé com a mesma roupa e as mesmas proporções."))
        self.reuse_pose.toggled.connect(self.refresh)
        options = QHBoxLayout()
        self.spec = QLabel()
        options.addWidget(self.reuse_pose)
        options.addStretch()
        options.addWidget(self.spec)
        layout.addLayout(options)

    def actions(self, footer, button):
        self.replace_btn = button(tr("Substituir atual"), lambda: self.choose(True))
        self.replace_btn.setToolTip(tr("Solte os pontos fixos em Apoios para substituir a figura.") if self.pinned else
                                    tr("Troca a figura selecionada e conserva sua posição e rotação."))
        self.add_btn = button(tr("Adicionar à cena"), lambda: self.choose(False))
        primary(self.add_btn)
        footer.addWidget(self.replace_btn)
        footer.addWidget(self.add_btn)

    def saved_message(self):
        if self.pinned:
            return tr("Cópia salva neste computador. Para substituir o manequim atual, solte os pontos fixos em Apoios.")
        return tr("Cópia salva. Abra Meus manequins em outro desenho para reutilizá-la.")

    def refresh(self, *_args):
        row = self.entries.currentRow()
        self.selection = None
        self.remove_btn.setEnabled(row >= 0)
        self.reuse_pose.setEnabled(row >= 0)
        self.spec.clear()
        self.preview.setText(tr("Salve seu primeiro manequim\npara vê-lo aqui."))
        if row >= 0:
            try:
                model = library.instantiate(self.records[row][1], self.reuse_pose.isChecked())
                self.draw_preview(model)
                self.selection = model
                base = (tr("Neutra"), tr("Masculina"), tr("Feminina"))[model.get("base", 0)]
                self.spec.setText("%s  ·  %d%%  ·  %s" % (base, model.get("scale", 100),
                                  tr("Pose salva") if self.reuse_pose.isChecked() else tr("Em pé")))
            except ValueError as exc:
                self.preview.setText(tr("Prévia indisponível"))
                self.message.setText(str(exc))
        self.add_btn.setEnabled(self.selection is not None)
        self.replace_btn.setEnabled(self.selection is not None and not self.pinned)


class PoseDialog(_ShelfDialog):
    heading = "Minhas poses"
    save_title = "Salvar a pose atual"
    name_hint = "Nome da pose"
    save_label = "Salvar pose"
    collection = "Poses neste computador"
    intro = "Escolha uma pose para ver como ela fica no personagem atual. As medidas e a roupa continuam iguais."

    def options(self, layout):
        row = QHBoxLayout()
        self.subject = QLabel()
        self.subject.setTextFormat(Qt.PlainText)
        self.subject.setWordWrap(True)
        self.subject.setText(tr("Prévia em ") + self.source["name"])
        row.addWidget(self.subject, 1)
        self.adapt = QCheckBox(tr("Ajustar braços"))
        self.adapt.setToolTip(tr("Tenta afastar os braços do tronco mantendo os comprimentos. "
                              "Desmarque para comparar com o gesto original."))
        self.adapt.setChecked(True)
        self.adapt.setVisible(False)
        self.adapt.toggled.connect(self.refresh)
        row.addWidget(self.adapt)
        self.view = QComboBox()
        self.view.setAccessibleName(tr("Ângulo da prévia"))
        self.view.addItems([tr("Três quartos"), tr("Frente"), tr("Perfil"), tr("Costas"), tr("Câmera da cena")])
        self.view.currentIndexChanged.connect(self.refresh)
        self.view.setMinimumHeight(29)
        row.addWidget(self.view)
        layout.addLayout(row)

    def actions(self, footer, button):
        self.apply_btn = button(tr("Aplicar pose"), lambda: self.choose(False))
        primary(self.apply_btn)
        footer.addWidget(self.apply_btn)

    def saved_message(self):
        return tr("Pose salva. Em qualquer cena, selecione outro manequim e abra Minhas poses para usá-la.")

    def _fit(self, points, level):
        if not (self.board.protect and self.board.linked):
            return points, None
        models = self.board.members(points)
        index = self.board.index
        models[index]["floor_level"] = level
        guard = collision.Guard(models, index)
        if not guard.contacts(points):
            return points, None
        fitted = guard.fit_arms(points)
        if fitted is not None:
            self.adapt.setVisible(True)
            if self.adapt.isChecked():
                points = fitted
        contacts = guard.contacts(points)
        if any(peer is not None for _, peer, _ in contacts):
            return points, tr("Esta pose encosta em outro manequim. Confira a distância entre eles na cena.")
        if contacts:
            return points, tr("Há sobreposição neste corpo. Confira a prévia de perfil ou ajuste a pose depois de aplicar.")
        return points, tr("Os braços foram ajustados ao corpo. Desmarque Ajustar braços para comparar.")

    def refresh(self, *_args):
        row = self.entries.currentRow()
        self.selection = None
        self.remove_btn.setEnabled(row >= 0)
        self.adapt.setVisible(False)
        self.view.setEnabled(row >= 0)
        self.preview.setText(tr("Salve sua primeira pose\npara vê-la aqui."))
        if row >= 0:
            try:
                gesture = self.records[row][1]["gesture"]
                points, level = posture.transfer(gesture, self.source)
                points, note = self._fit(points, level)
                current = self.board.yaw - self.source["turn"], self.board.pitch
                angles = ((-25, 7), (0, 0), (90, 0), (180, 0), current)[self.view.currentIndex()]
                self.draw_preview(dict(self.source, points=points, floor_level=level), angles)
                if not self.board.allows(points):
                    self.message.setText(tr("Um ponto fixo impede esta pose. Solte os pontos em Apoios para aplicá-la."))
                else:
                    self.selection = (points, level)
                    if self.source.get("pin_hands") or "table" in self.source:
                        note = tr("Aplicar solta as mãos e retira a mesa. ") + (note or "")
                    if note or not self.store.skipped:
                        self.message.setText(note or tr(self.intro))
            except ValueError as exc:
                self.preview.setText(tr("Prévia indisponível"))
                self.message.setText(str(exc))
        self.apply_btn.setEnabled(self.selection is not None)
