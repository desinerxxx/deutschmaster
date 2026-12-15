"""Sınavlar: seviye sınavını çöz, tüm sorular cevaplanmadan sonuç verme, sonucu kaydet ve geçmişi göster."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config.settings import LEVELS
from database.sqlite.content_repository import ContentRepository, ExamItem
from database.sqlite.repository import ProgressRepository
from database.sqlite.statistics import build_statistics
from ui.widgets import Card, make_label


class ExamPage(QWidget):
    def __init__(self, content: ContentRepository, progress: ProgressRepository,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._content = content
        self._progress = progress
        self._exams: tuple[ExamItem, ...] = ()
        self._exam: ExamItem | None = None
        self._groups: list[QButtonGroup] = []
        self._started = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(14)
        layout.addWidget(make_label("Sınavlar", "PageTitle"))
        layout.addWidget(make_label(
            "Sınavı çözün. Tüm soruları cevaplamadan sonuç alınamaz. Sonuç kaydedilir ve geçmişte görünür.",
            "CardSub", wrap=True))

        row = QHBoxLayout()
        self._level = QComboBox()
        self._level.addItems(list(LEVELS))
        self._level.currentIndexChanged.connect(lambda _i: self._load_level())
        self._exam_pick = QComboBox()
        self._exam_pick.currentIndexChanged.connect(lambda _i: self._select_exam())
        row.addWidget(QLabel("Seviye:"))
        row.addWidget(self._level)
        row.addWidget(QLabel("Sınav:"))
        row.addWidget(self._exam_pick, 1)
        layout.addLayout(row)

        self._description = make_label("", "CardSub", wrap=True)
        layout.addWidget(self._description)

        buttons = QHBoxLayout()
        self._start_btn = self._button("Sınavı başlat", primary=True, slot=self.start_exam)
        self._finish_btn = self._button("Sınavı bitir", primary=False, slot=self.finish_exam)
        buttons.addWidget(self._start_btn)
        buttons.addWidget(self._finish_btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._questions_box = QWidget()
        self._questions_layout = QVBoxLayout(self._questions_box)
        self._questions_layout.setContentsMargins(0, 0, 0, 0)
        self._questions_layout.setSpacing(8)
        self._scroll.setWidget(self._questions_box)
        layout.addWidget(self._scroll, 1)

        self._result = make_label("", "CardTitle", wrap=True)
        layout.addWidget(self._result)
        self._history = Card("Bu seviyedeki denemeler")
        self._history_text = make_label("", "CardSub", wrap=True)
        self._history.add(self._history_text)
        layout.addWidget(self._history)

        self._load_level()

    # ---- veri ----------------------------------------------------------------
    def refresh(self) -> None:
        self._show_history()

    def _load_level(self) -> None:
        self._exams = self._content.exams(self._level.currentText())
        self._exam_pick.blockSignals(True)
        self._exam_pick.clear()
        for exam in self._exams:
            self._exam_pick.addItem(exam.title)
        self._exam_pick.blockSignals(False)
        self._select_exam()

    def _select_exam(self) -> None:
        row = self._exam_pick.currentIndex()
        self._exam = self._exams[row] if 0 <= row < len(self._exams) else None
        self._clear_questions()
        self._started = False
        self._result.setText("")
        if self._exam is None:
            self._description.setText("Bu seviyede yayımlanmış sınav yok.")
            self._start_btn.setEnabled(False)
        else:
            self._description.setText(
                f"{self._exam.description} Soru sayısı: {len(self._exam.questions)}."
            )
            self._start_btn.setEnabled(True)
        self._finish_btn.setEnabled(False)
        self._show_history()

    # ---- sınav akışı ---------------------------------------------------------------
    def start_exam(self) -> None:
        if self._exam is None:
            return
        self._clear_questions()
        self._result.setText("")
        for number, question in enumerate(self._exam.questions, start=1):
            self._questions_layout.addWidget(make_label(f"{number}. {question.question}", "CardTitle", wrap=True))
            group = QButtonGroup(self)
            for option_index, option in enumerate(question.options):
                radio = QRadioButton(option)
                group.addButton(radio, option_index)
                self._questions_layout.addWidget(radio)
            self._groups.append(group)
        self._questions_layout.addStretch(1)
        self._started = True
        self._finish_btn.setEnabled(True)

    def unanswered(self) -> int:
        return sum(1 for group in self._groups if group.checkedId() == -1)

    def finish_exam(self) -> int | None:
        """Sınavı değerlendirir ve kaydeder. Tüm sorular cevaplanmadıysa None döner."""
        if self._exam is None or not self._started:
            return None
        missing = self.unanswered()
        if missing:
            self._result.setText(f"Sınavı bitirmek için tüm soruları cevaplayın. Cevaplanmayan: {missing}.")
            return None
        correct = sum(
            1 for group, question in zip(self._groups, self._exam.questions)
            if group.checkedId() == question.answer
        )
        total = len(self._exam.questions)
        score = self._progress.record_exam_result(self._exam.id, correct, total - correct)
        verdict = "Geçtiniz." if score >= self._exam.passing_score else "Kaldınız."
        self._result.setText(
            f"Puanınız: {score}. {correct} / {total} doğru. {verdict} "
            f"(geçme puanı: {self._exam.passing_score})"
        )
        self._started = False
        self._finish_btn.setEnabled(False)
        self._show_history()
        return score

    # ---- yardımcılar ----------------------------------------------------------------
    def _clear_questions(self) -> None:
        self._groups = []
        while self._questions_layout.count():
            item = self._questions_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _show_history(self) -> None:
        if self._exam is None:
            self._history_text.setText("")
            return
        stats = build_statistics(self._progress.session_factory)
        attempts = [a for a in stats.attempts if a.level == self._exam.level]
        if not attempts:
            self._history_text.setText("Henüz deneme yok.")
            return
        lines = [
            f"{a.completed_at:%d.%m.%Y %H:%M} · {a.exam_title} · {a.score} puan · "
            f"{'geçti' if a.passed else 'kaldı'}"
            for a in attempts[:10]
        ]
        self._history_text.setText("\n".join(lines))

    @staticmethod
    def _button(text: str, primary: bool, slot) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setObjectName("Primary")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: slot())
        return button

    # ---- test yardımcıları ------------------------------------------------------------
    @property
    def question_count(self) -> int:
        return len(self._groups)

    @property
    def result_text(self) -> str:
        return self._result.text()

    def answer(self, index: int, option: int) -> None:
        self._groups[index].button(option).setChecked(True)

    def set_level(self, level: str) -> None:
        self._level.setCurrentText(level)
