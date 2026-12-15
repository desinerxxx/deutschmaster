"""Kelime Öğren: seviyeye ve aramaya göre kelime listesi, öğrenme durumu ve örnek cümle."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.sqlite.content_repository import ContentRepository
from ui.widgets import Card, make_label

ALL_LEVELS = "Tümü"


class VocabularyPage(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, content: ContentRepository, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label("Kelime Öğren", "PageTitle"))
        self._summary = make_label("", "CardSub")
        layout.addWidget(self._summary)

        row = QHBoxLayout()
        self._level = QComboBox()
        self._level.addItems([ALL_LEVELS, "A1", "A2", "B1"])
        self._level.currentIndexChanged.connect(lambda _i: self.refresh())
        self._search = QLineEdit()
        self._search.setPlaceholderText("Almanca veya Türkçe ara")
        self._search.textChanged.connect(lambda _t: self.refresh())
        flashcard_btn = QPushButton("Flashcard ile çalış")
        flashcard_btn.setObjectName("Primary")
        flashcard_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        flashcard_btn.clicked.connect(lambda _checked=False: self.navigate_requested.emit("flashcard"))
        row.addWidget(QLabel("Seviye:"))
        row.addWidget(self._level)
        row.addWidget(self._search, 1)
        row.addWidget(flashcard_btn)
        layout.addLayout(row)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["Kelime", "Anlamı", "Tür", "Durum"])
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.itemSelectionChanged.connect(self._show_example)
        layout.addWidget(self._table, 1)

        self._example = Card("Örnek cümle")
        self._example_text = make_label("Bir kelime seçin.", "CardSub")
        self._example.add(self._example_text)
        layout.addWidget(self._example)

        self._words: tuple = ()
        self.refresh()

    def refresh(self) -> None:
        level = None if self._level.currentText() == ALL_LEVELS else self._level.currentText()
        summary = self._content.word_summary(level)
        self._summary.setText(
            f"Toplam {summary['toplam']} kelime · öğrenildi {summary['öğrenildi']} · "
            f"öğreniliyor {summary['öğreniliyor']} · yeni {summary['yeni']}"
        )
        self._words = self._content.words(level, self._search.text())
        self._table.setRowCount(len(self._words))
        for row, word in enumerate(self._words):
            cells = [word.display, word.turkish_meaning, word.word_type, word.status]
            for column, text in enumerate(cells):
                self._table.setItem(row, column, QTableWidgetItem(text))
        self._show_example()

    def _show_example(self) -> None:
        rows = self._table.selectionModel().selectedRows() if self._table.selectionModel() else []
        if not rows or rows[0].row() >= len(self._words):
            self._example_text.setText("Bir kelime seçin.")
            return
        word = self._words[rows[0].row()]
        text = f"{word.example_sentence}\n{word.example_translation}"
        if word.plural:
            text = f"Çoğul: {word.plural}\n" + text
        self._example_text.setText(text)

    # ---- test yardımcıları ----------------------------------------------------
    @property
    def row_count(self) -> int:
        return self._table.rowCount()

    def select_row(self, row: int) -> None:
        self._table.selectRow(row)

    def set_level(self, level: str) -> None:
        self._level.setCurrentText(level)

    def set_search(self, text: str) -> None:
        self._search.setText(text)
