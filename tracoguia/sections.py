"""Seções compactas para o painel e o editor. Seguem a paleta do Krita."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget


class Section(QPushButton):
    """O título mostra as escolhas atuais mesmo com a seção fechada."""
    def __init__(self, parent_layout, title, group):
        super().__init__()
        self.title = title
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setMinimumHeight(max(34, self.fontMetrics().height() + 14))
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setStyleSheet("""
            QPushButton { background: rgba(120,130,134,15); border: 1px solid transparent; border-radius: 4px; }
            QPushButton:hover { background: rgba(120,130,134,35); }
            QPushButton:checked { background: rgba(48,150,133,36); }
            QPushButton:focus { border-color: palette(highlight); }
            QLabel { background: transparent; border: none; }
        """)
        labels = QHBoxLayout(self)
        labels.setContentsMargins(9, 2, 9, 2)
        labels.setSpacing(6)
        self.arrow = QLabel("▸")
        title_label = QLabel(title)
        font = self.font()
        font.setBold(True)
        title_label.setFont(font)
        self.note = QLabel()
        self.note.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        for label in (self.arrow, title_label, self.note):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            labels.addWidget(label, int(label is self.note))
        self.content = QWidget()
        self.box = QVBoxLayout(self.content)
        self.box.setContentsMargins(6, 2, 6, 6)
        self.box.setSpacing(6)
        self.content.hide()
        parent_layout.addWidget(self)
        parent_layout.addWidget(self.content)
        self.group = group
        group.append(self)
        self.toggled.connect(self._reveal)
        self.summary("")

    def summary(self, text):
        self.note.setText(text)
        self.setAccessibleName((self.title + " " + text).strip())

    def _reveal(self, opened):
        if opened:
            for other in self.group:
                if other is not self:
                    other.setChecked(False)
        self.arrow.setText("▾" if opened else "▸")
        self.content.setVisible(opened)


def primary(button):
    button.setStyleSheet("""
        QPushButton { background: #17675f; color: white; border: 1px solid #17675f;
                      border-radius: 4px; padding: 5px 8px; font-weight: bold; }
        QPushButton:hover { background: #1d796f; }
        QPushButton:pressed { background: #11534c; }
        QPushButton:focus { border: 2px solid palette(highlight); }
        QPushButton:disabled { background: rgba(120,130,134,30); color: palette(text); border: none; }
    """)
