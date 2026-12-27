"""Controles compactos para editar as medidas de uma figura de cada vez."""

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractSpinBox, QCheckBox, QHBoxLayout, QLabel, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

from .i18n import tr
from .scene3d import MEASURES
from .sections import Section


GROUPS = (
    ("Cabeça e tronco", (
        ("head", "Cabeça", "Tamanho da cabeça"),
        ("neck", "Pescoço", "Comprimento do pescoço"),
        ("shoulders", "Ombros", "Distância entre os ombros"),
        ("chest", "Tórax", "Largura do tórax"),
        ("waist", "Cintura", "Largura da cintura"),
        ("hips", "Quadril", "Distância entre os quadris"),
        ("torso", "Tronco", "Comprimento do tronco"),
    )),
    ("Braços e mãos", (
        ("upper_arm", "Braço", "Do ombro ao cotovelo"),
        ("forearm", "Antebraço", "Do cotovelo ao pulso"),
        ("arm_width", "Largura", "Largura do braço e do antebraço"),
        ("hand", "Mão", "Tamanho da mão"),
    )),
    ("Pernas e pés", (
        ("thigh", "Coxa", "Do quadril ao joelho"),
        ("shin", "Canela", "Do joelho ao tornozelo"),
        ("leg_width", "Largura", "Largura da coxa e da canela"),
        ("foot", "Pé", "Tamanho do pé"),
    )),
)
PAIRS = (("upper_arm", "forearm"), ("thigh", "shin"))


def build(editor, side, group, menu, action):
    section = editor.measure_section = Section(side, tr("Proporções"), group)
    section.box.setSpacing(5)
    choices = editor.measure_group = menu(tr("Região do corpo"))
    section.box.addWidget(choices)
    editor.measures, editor.measure_links = {}, {}
    pages = []
    for title, controls in GROUPS:
        choices.addItem(tr(title))
        page = QWidget()
        pages.append(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        for key, name, tip in controls:
            name, tip = tr(name), tr(tip)
            row = QHBoxLayout()
            row.setSpacing(4)
            caption = QLabel(name)
            caption.setMinimumWidth(caption.fontMetrics().horizontalAdvance(tr("Antebraço")))
            row.addWidget(caption)
            slider = QSlider(Qt.Horizontal)
            slider.setFocusPolicy(Qt.StrongFocus)
            row.addWidget(slider, 1)
            field = QSpinBox()
            field.setButtonSymbols(QAbstractSpinBox.NoButtons)
            field.setAlignment(Qt.AlignCenter)
            field.setSuffix("%")
            field.setKeyboardTracking(False)
            field.setMinimumHeight(24)
            row.addWidget(field)
            caption.setBuddy(field)
            caption.setToolTip(tip)
            for widget in (slider, field):
                widget.setRange(*MEASURES[key])
                widget.setValue(100)
                widget.setAccessibleName(tip)
                widget.setToolTip(tip + tr(". Digite a porcentagem no campo à direita."))
                widget.valueChanged.connect(lambda value, k=key: editor.change_measure(k, value))
            slider.sliderPressed.connect(editor.start_position)
            slider.sliderReleased.connect(editor.finish_position)
            editor.measures[key] = slider, field
            layout.addLayout(row)
        if controls[0][0] in ("upper_arm", "thigh"):
            link = QCheckBox(tr("Vincular comprimentos"))
            link.setToolTip(tr("O próximo ajuste aplica a mesma porcentagem aos dois segmentos."))
            layout.addWidget(link)
            editor.measure_links[controls[0][0]] = link
        section.box.addWidget(page)
        page.setVisible(len(pages) == 1)

    def show_page(index):
        for i, page in enumerate(pages):
            page.setVisible(i == index)
        editor.update_tip()

    choices.currentIndexChanged.connect(show_page)
    editor.reset_measures = action(tr("Restaurar proporções"), editor.reset_proportions)
    editor.reset_measures.setToolTip(tr("Voltar todas as medidas desta figura a 100%. A altura e o tipo de corpo ficam iguais."))
    section.box.addWidget(editor.reset_measures)


def sync(editor, values):
    changed = sum(v != 100 for v in values.values())
    note = (tr("1 ajuste") if changed == 1 else tr("%d ajustes") % changed) if changed else tr("Padrão")
    editor.measure_section.summary(note)
    editor.reset_measures.setEnabled(bool(changed))
    for key, widgets in editor.measures.items():
        for w in widgets:
            value = values.get(key, 100)
            if w.value() != value:
                blocked = w.blockSignals(True)
                w.setValue(value)
                w.blockSignals(blocked)
