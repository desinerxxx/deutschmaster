"""Çoktan seçmeli alıştırma seti.

Kullanıcı bir seçenek işaretler ve "Kontrol et"e basar. Tüm sorular doğruysa `changed(True)`
yayılır. Herhangi bir seçim değişirse durum sıfırlanır ve yeniden kontrol gerekir.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import make_label


class ExerciseSet(QWidget):
    changed = Signal(bool)

    def __init__(self, exercises: Sequence[dict[str, Any]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._exercises = list(exercises)
        self._groups: list[QButtonGroup] = []
        self._feedback: list[QLabel] = []
        self._all_correct = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        for index, exercise in enumerate(self._exercises):
            layout.addWidget(make_label(f"{index + 1}. {exercise['question']}", "CardTitle"))
            group = QButtonGroup(self)
            for option_index, option in enumerate(exercise["options"]):
                radio = QRadioButton(option)
                radio.setCursor(Qt.CursorShape.PointingHandCursor)
                radio.toggled.connect(self._on_toggled)
                group.addButton(radio, option_index)
                layout.addWidget(radio)
            self._groups.append(group)
            feedback = make_label("", "CardSub")
            self._feedback.append(feedback)
            layout.addWidget(feedback)

        footer = QHBoxLayout()
        self._check_btn = QPushButton("Kontrol et")
        self._check_btn.setObjectName("Primary")
        self._check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_btn.clicked.connect(self.check)
        footer.addWidget(self._check_btn)
        footer.addStretch(1)
        layout.addLayout(footer)

    # ---- durum ----------------------------------------------------------------
    @property
    def all_correct(self) -> bool:
        return self._all_correct

    @property
    def question_count(self) -> int:
        return len(self._exercises)

    def selected(self, question: int) -> int | None:
        group = self._groups[question]
        button = group.checkedButton()
        return None if button is None else group.id(button)

    # ---- eylemler -------------------------------------------------------------
    def select(self, question: int, option: int) -> None:
        """Bir soruda seçeneği işaretler (kullanıcı tıklamasıyla aynı etkiyi yapar)."""
        self._groups[question].button(option).setChecked(True)

    def check(self) -> bool:
        """Tüm soruları değerlendirir. Hepsi doğruysa True döner."""
        results: list[bool] = []
        for index, exercise in enumerate(self._exercises):
            chosen = self.selected(index)
            label = self._feedback[index]
            if chosen is None:
                label.setText("Bir seçenek işaretleyin.")
                results.append(False)
            elif chosen == exercise["answer"]:
                label.setText(f"Doğru ✓ — {exercise['explanation']}")
                results.append(True)
            else:
                label.setText(f"Yanlış. {exercise['explanation']}")
                results.append(False)
        self._set_all_correct(all(results))
        return self._all_correct

    # ---- iç işleyiş -------------------------------------------------------------
    def _on_toggled(self, checked: bool) -> None:
        if checked:
            self._set_all_correct(False)

    def _set_all_correct(self, value: bool) -> None:
        if value != self._all_correct:
            self._all_correct = value
            self.changed.emit(value)
