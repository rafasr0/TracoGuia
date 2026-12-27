"""Biblioteca do perfil. A prévia usa a mesma câmera do editor 3D."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
)

from .i18n import tr
from . import collision, library, pose_samples, posture, previews, scene3d
from .gallery import PoseStrip, Preview
from .sections import primary, tab_bar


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
        self.message = QLabel()
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(self.fontMetrics().lineSpacing() * 2)
        self.message.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.message.setToolTip(str(self.store.folder))
        self.build(layout, save, title, button)
        self.reload()

    def build(self, layout, save, title, button):
        layout.addWidget(title(tr(self.save_title)))
        layout.addLayout(save)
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
    name_hint = "Nome da pose"
    save_label = "Salvar pose"

    def build(self, layout, save, title, button):
        available = self.parentWidget().screen().availableGeometry()
        self.resize(min(776, int(available.width() * .94)), min(680, int(available.height() * .90)))
        layout.setContentsMargins(12, 11, 12, 10)
        layout.setSpacing(7)
        save.insertWidget(0, title(tr("Pose do editor")))
        current = QLabel()
        current.setAccessibleName(tr("Pose do editor"))
        current.setFixedSize(44, 36)
        current.setScaledContents(True)
        try:
            image = previews.render([previews.local_model(self.source, self.source["points"],
                                     self.source["floor_level"])], 0, previews.THUMB_ANGLE,
                                    current.size() * 2)
            current.setPixmap(QPixmap.fromImage(image))
        except (ValueError, ArithmeticError):
            current.hide()
        save.insertWidget(0, current)
        self.save_btn.setToolTip(tr("Salva a pose que está no editor 3D, com uma miniatura automática."))
        layout.addLayout(save)

        header = QHBoxLayout()
        self.collections = tab_bar()
        self.collections.setAccessibleName(tr("Galeria de poses"))
        self.collections.addTab(tr("Minhas poses"))
        self.collections.addTab(tr("Exemplos"))
        self.collections.setExpanding(False)
        self.collections.setDrawBase(False)
        self.collections.currentChanged.connect(self.show_collection)
        header.addWidget(self.collections)
        self.subject = QLabel()
        self.subject.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.subject.setTextFormat(Qt.PlainText)
        self.subject.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        header.addWidget(self.subject, 1)
        layout.addLayout(header)

        line = QHBoxLayout()
        line.addWidget(title(tr("Câmera da cena")))
        line.addStretch()
        line.addWidget(QLabel(tr("Comparar")))
        self.view = QComboBox()
        self.view.setAccessibleName(tr("Ângulo da prévia"))
        for name, angles in ((tr("Perfil"), (90, 0)), (tr("Frente"), (0, 0)),
                             (tr("Três quartos"), (40, 8)), (tr("Costas"), (180, 0)),
                             (tr("De cima"), (12, 55)), (tr("De baixo"), (12, -50))):
            self.view.addItem(name, angles)
        self.view.currentIndexChanged.connect(self.compare)
        self.view.setMinimumSize(126, 29)
        line.addWidget(self.view)
        layout.addLayout(line)
        views = QHBoxLayout()
        views.setSpacing(9)
        self.scene_preview = Preview(tr("Câmera da cena"))
        self.preview = Preview(tr("Ângulo da prévia"))
        views.addWidget(self.scene_preview, 1)
        views.addWidget(self.preview, 1)
        layout.addLayout(views, 3)

        self.entries = PoseStrip(self.icon_for_row)
        self.entries.currentRowChanged.connect(self.refresh)
        self.entries.itemDoubleClicked.connect(lambda item: self.choose(False))
        layout.addWidget(self.entries, 1)
        self.adapt = QCheckBox(tr("Ajustar braços"))
        self.adapt.setToolTip(tr("Tenta afastar os braços do tronco mantendo os comprimentos. "
                                 "Desmarque para comparar com o gesto original."))
        self.adapt.setChecked(True)
        self.adapt.toggled.connect(self.refresh)
        footer = QHBoxLayout()
        self.remove_btn = button(tr("Excluir da biblioteca…"), self.remove)
        footer.addWidget(self.remove_btn)
        footer.addWidget(self.adapt)
        footer.addStretch()
        footer.addWidget(button(tr("Fechar"), self.reject))
        self.apply_btn = button(tr("Aplicar pose"), lambda: self.choose(False))
        primary(self.apply_btn)
        footer.addWidget(self.apply_btn)
        self.message.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.message.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(self.message)
        layout.addLayout(footer)
        self.notice = ""
        self.saved = []
        self.last_rows = [0, 1]
        self.collection = None
        self.comparison = None

    def reload(self, uid=None):
        self.notice = ""
        try:
            self.saved = self.store.items()
            if self.store.skipped:
                self.notice = tr("%d arquivo(s) sem leitura. Mantive os originais no disco.") % self.store.skipped
        except (OSError, ValueError) as exc:
            self.saved = []
            self.notice = str(exc)
        self.collections.setTabText(0, "%s (%d)" % (tr("Minhas poses"), len(self.saved)))
        tab = 1 if self.collection is None and not self.saved else 0
        self.collections.blockSignals(True)
        self.collections.setCurrentIndex(tab)
        self.collections.blockSignals(False)
        self.show_collection(tab, uid)

    def show_collection(self, tab, uid=None):
        if self.collection is not None:
            self.last_rows[self.collection] = max(0, self.entries.currentRow())
        self.collection = tab
        self.records = pose_samples.examples() if tab else self.saved
        row = min(self.last_rows[tab], len(self.records)-1)
        if uid:
            row = next((i for i, (key, _) in enumerate(self.records) if key == uid), row)
        self.remove_btn.setVisible(not tab and bool(self.records))
        self.entries.populate(self.records, row)
        self.refresh()

    def icon_for_row(self, row):
        uid, item = self.records[row]
        if self.collection:
            try:
                return previews.thumbnail(item["gesture"], self.source)
            except (ArithmeticError, ValueError):
                return None
        return self.store.thumbnail(uid, self.source, item)

    def remove(self):
        if not self.collection:
            super().remove()

    def saved_message(self):
        if self.message.text() == tr("Clique para comparar. Clique duas vezes para aplicar."):
            return tr("Pose salva. A miniatura acompanha o gesto na galeria.")
        return tr("Pose salva.") + " " + self.message.text()

    def compare(self, *_args):
        if self.comparison is not None:
            self.preview.display([self.comparison], 0, self.view.currentData(), self.board.show_floor)

    def _caption(self, text):
        self.subject.setToolTip(text)
        self.subject.setText(self.subject.fontMetrics().elidedText(
            text, Qt.ElideMiddle, max(80, self.subject.width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "subject"):
            self._caption(self.subject.toolTip())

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
        self.selection = self.comparison = None
        self.adapt.setVisible(False)
        self.apply_btn.setEnabled(False)
        self.remove_btn.setEnabled(not self.collection and row >= 0)
        self.view.setEnabled(False)
        if row < 0:
            self._caption(self.source["name"])
            self.message.setText(self.notice or tr("Dê um nome à pose do editor e clique em Salvar pose."))
            self.scene_preview.empty(tr("Salve sua primeira pose\npara vê-la aqui."))
            self.preview.empty(tr("Escolha uma pose em Exemplos."))
            return
        self.entries.ensure_icon(row)
        record = self.records[row][1]
        self._caption(record["name"] + "  ·  " + self.source["name"])
        try:
            points, level = posture.transfer(record["gesture"], self.source)
            points, note = self._fit(points, level)
            models = self.board.members(points)
            model = models[self.board.index]
            model["floor_level"] = level
            model.pop("table", None)
            self.scene_preview.display(models, self.board.index, (self.board.yaw, self.board.pitch),
                                       self.board.show_floor)
            self.comparison = previews.local_model(self.source, points, level)
            self.view.setEnabled(True)
            self.compare()
            if not self.board.allows(points):
                note = tr("Um ponto fixo impede esta pose. Solte os pontos em Apoios para aplicá-la.")
            else:
                self.selection = (points, level)
                self.apply_btn.setEnabled(True)
                if self.source.get("pin_hands") or "table" in self.source:
                    note = tr("Aplicar solta as mãos e retira a mesa. ") + (note or "")
            self.message.setText(note or self.notice or tr("Clique para comparar. Clique duas vezes para aplicar."))
        except ValueError as exc:
            self.scene_preview.empty(tr("Prévia indisponível"))
            self.preview.empty(tr("Prévia indisponível"))
            self.message.setText(str(exc))
