"""Okuma, Yazma ve Çeviri ekranları. Hepsi core/practice.py paketini kullanır; dış servis yoktur."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import LEVELS
from core.practice import (
    PracticeError,
    PracticeSet,
    check_translation,
    check_writing,
    load_practice,
)
from ui.widgets import Card, make_label


class _PracticeBase(QWidget):
    """Seviye seçimi, paket önbelleği ve hata mesajı ortaktır."""

    def __init__(self, title: str, hint: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cache: dict[str, PracticeSet] = {}
        self._practice: PracticeSet | None = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(32, 28, 32, 28)
        self._layout.setSpacing(14)
        self._layout.addWidget(make_label(title, "PageTitle"))
        self._layout.addWidget(make_label(hint, "CardSub", wrap=True))

        row = QHBoxLayout()
        self._level = QComboBox()
        self._level.addItems(list(LEVELS))
        self._level.currentIndexChanged.connect(lambda _i: self._load_level())
        row.addWidget(QLabel("Seviye:"))
        row.addWidget(self._level)
        row.addStretch(1)
        self._layout.addLayout(row)

        self._error = make_label("", "CardSub", wrap=True)
        self._layout.addWidget(self._error)

    def _load_level(self) -> None:
        level = self._level.currentText()
        try:
            if level not in self._cache:
                self._cache[level] = load_practice(level)
            self._practice = self._cache[level]
            self._error.setText("")
        except PracticeError as exc:
            self._practice = None
            self._error.setText(f"Bu seviyenin alıştırmaları yüklenemedi: {exc}")
        self._on_practice_changed()

    def _on_practice_changed(self) -> None:  # alt sınıflar uygular
        raise NotImplementedError

    def set_level(self, level: str) -> None:
        self._level.setCurrentText(level)

    @property
    def level_practice(self) -> PracticeSet | None:
        return self._practice


class ReadingPage(_PracticeBase):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Okuma",
            "Metni okuyun, soruları cevaplayın ve kontrol edin. Yanlış cevaplarda açıklama gösterilir.",
            parent,
        )
        self._text_pick = QComboBox()
        self._text_pick.currentIndexChanged.connect(lambda _i: self._show_text())
        self._layout.addWidget(self._text_pick)

        card = Card("Metin")
        self._text = make_label("", "CardValue", wrap=True)
        card.add(self._text)
        self._layout.addWidget(card)

        self._questions_card = Card("Sorular")
        self._questions_box = QWidget()
        self._questions_layout = QVBoxLayout(self._questions_box)
        self._questions_layout.setContentsMargins(0, 0, 0, 0)
        self._questions_card.add(self._questions_box)
        self._layout.addWidget(self._questions_card)

        row = QHBoxLayout()
        check = QPushButton("Kontrol et")
        check.setObjectName("Primary")
        check.setCursor(Qt.CursorShape.PointingHandCursor)
        check.clicked.connect(lambda _checked=False: self.check_answers())
        row.addWidget(check)
        row.addStretch(1)
        self._layout.addLayout(row)
        self._result = make_label("", "CardTitle", wrap=True)
        self._layout.addWidget(self._result)
        self._layout.addStretch(1)

        self._groups: list[tuple[QButtonGroup, object]] = []
        self._load_level()

    def _on_practice_changed(self) -> None:
        self._text_pick.blockSignals(True)
        self._text_pick.clear()
        if self._practice:
            for text in self._practice.reading:
                self._text_pick.addItem(text.title)
        self._text_pick.blockSignals(False)
        self._show_text()

    def _show_text(self) -> None:
        self._clear_questions()
        self._result.setText("")
        if not self._practice or not self._practice.reading:
            self._text.setText("")
            return
        item = self._practice.reading[max(self._text_pick.currentIndex(), 0)]
        self._text.setText(item.text)
        for index, question in enumerate(item.questions):
            self._questions_layout.addWidget(make_label(f"{index + 1}. {question.question}", "CardTitle", wrap=True))
            group = QButtonGroup(self)
            for option_index, option in enumerate(question.options):
                radio = QRadioButton(option)
                group.addButton(radio, option_index)
                self._questions_layout.addWidget(radio)
            self._groups.append((group, question))

    def _clear_questions(self) -> None:
        self._groups = []
        while self._questions_layout.count():
            widget = self._questions_layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()

    def check_answers(self) -> int:
        """Doğru cevap sayısını döner ve sonucu gösterir."""
        if not self._groups:
            return 0
        correct = 0
        lines = []
        for number, (group, question) in enumerate(self._groups, start=1):
            chosen = group.checkedId()
            if chosen == question.answer:
                correct += 1
                lines.append(f"{number}. Doğru.")
            elif chosen == -1:
                lines.append(f"{number}. Cevaplanmadı. {question.explanation}")
            else:
                lines.append(f"{number}. Yanlış. {question.explanation}")
        self._result.setText(f"{correct} / {len(self._groups)} doğru\n" + "\n".join(lines))
        return correct

    @property
    def question_count(self) -> int:
        return len(self._groups)


class WritingPage(_PracticeBase):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Yazma",
            "Görevi okuyun, Almanca yazın ve kontrol edin. Kontrol yalnızca uzunluğu ve zorunlu kalıpları denetler; dilbilgisini değerlendirmez.",
            parent,
        )
        self._task_pick = QComboBox()
        self._task_pick.currentIndexChanged.connect(lambda _i: self._show_task())
        self._layout.addWidget(self._task_pick)

        card = Card("Görev")
        self._prompt = make_label("", "CardValue", wrap=True)
        self._target = make_label("", "CardSub", wrap=True)
        card.add(self._prompt)
        card.add(self._target)
        self._layout.addWidget(card)

        self._editor = QPlainTextEdit()
        self._editor.setPlaceholderText("Almanca metninizi buraya yazın.")
        self._layout.addWidget(self._editor, 1)

        row = QHBoxLayout()
        check = QPushButton("Kontrol et")
        check.setObjectName("Primary")
        check.setCursor(Qt.CursorShape.PointingHandCursor)
        check.clicked.connect(lambda _checked=False: self.check_text())
        sample = QPushButton("Örnek cevabı göster")
        sample.setCursor(Qt.CursorShape.PointingHandCursor)
        sample.clicked.connect(lambda _checked=False: self.show_sample())
        row.addWidget(check)
        row.addWidget(sample)
        row.addStretch(1)
        self._layout.addLayout(row)
        self._result = make_label("", "CardTitle", wrap=True)
        self._layout.addWidget(self._result)
        self._load_level()

    def _on_practice_changed(self) -> None:
        self._task_pick.blockSignals(True)
        self._task_pick.clear()
        if self._practice:
            for task in self._practice.writing:
                self._task_pick.addItem(task.id)
        self._task_pick.blockSignals(False)
        self._show_task()

    def _current_task(self):
        if not self._practice or not self._practice.writing:
            return None
        return self._practice.writing[max(self._task_pick.currentIndex(), 0)]

    def _show_task(self) -> None:
        task = self._current_task()
        self._editor.clear()
        self._result.setText("")
        if task is None:
            self._prompt.setText("")
            self._target.setText("")
            return
        self._prompt.setText(task.prompt)
        self._target.setText(
            f"Hedef: {task.min_words}–{task.max_words} kelime. Kullanılacak kalıplar: {', '.join(task.required)}."
        )

    def check_text(self):
        task = self._current_task()
        if task is None:
            return None
        result = check_writing(task, self._editor.toPlainText())
        length = "Uzunluk uygun." if result.length_ok else (
            f"Uzunluk hedefin dışında ({result.word_count} kelime)."
        )
        missing = "Zorunlu kalıpların hepsi var." if not result.missing else (
            "Eksik kalıplar: " + ", ".join(result.missing) + "."
        )
        self._result.setText(f"{result.word_count} kelime. {length} {missing}")
        return result

    def show_sample(self) -> None:
        task = self._current_task()
        if task is not None:
            self._result.setText(f"Örnek cevap: {task.sample}")


class TranslationPage(_PracticeBase):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Çeviri",
            "Türkçe cümleyi Almancaya çevirin. Noktalama ve büyük/küçük harf farkı yok sayılır.",
            parent,
        )
        self._index = 0
        self._correct = 0
        self._asked = 0

        card = Card("Cümle")
        self._counter = make_label("", "CardSub")
        self._turkish = make_label("", "CardValue", wrap=True)
        card.add(self._counter)
        card.add(self._turkish)
        self._layout.addWidget(card)

        self._answer = QLineEdit()
        self._answer.setPlaceholderText("Almanca çevirinizi yazın")
        self._answer.returnPressed.connect(self.check)
        self._layout.addWidget(self._answer)

        row = QHBoxLayout()
        self._check_btn = QPushButton("Kontrol et")
        self._check_btn.setObjectName("Primary")
        self._check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._check_btn.clicked.connect(lambda _checked=False: self.check())
        self._reveal_btn = QPushButton("Cevabı göster")
        self._reveal_btn.clicked.connect(lambda _checked=False: self.reveal())
        self._next_btn = QPushButton("Sonraki cümle")
        self._next_btn.clicked.connect(lambda _checked=False: self.next_item())
        for btn in (self._check_btn, self._reveal_btn, self._next_btn):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(btn)
        row.addStretch(1)
        self._layout.addLayout(row)
        self._result = make_label("", "CardTitle", wrap=True)
        self._layout.addWidget(self._result)
        self._layout.addStretch(1)
        self._load_level()

    def _on_practice_changed(self) -> None:
        self._index = 0
        self._correct = 0
        self._asked = 0
        self._show_item()

    def _current(self):
        if not self._practice or not self._practice.translation:
            return None
        return self._practice.translation[self._index % len(self._practice.translation)]

    def _show_item(self) -> None:
        item = self._current()
        self._answer.clear()
        self._result.setText("")
        if item is None:
            self._turkish.setText("Bu seviyede çeviri cümlesi yok.")
            self._counter.setText("")
            return
        self._turkish.setText(item.turkish)
        self._counter.setText(f"Doğru: {self._correct} / {self._asked}")

    def check(self) -> bool | None:
        item = self._current()
        if item is None or not self._answer.text().strip():
            return None
        ok = check_translation(item, self._answer.text())
        self._asked += 1
        if ok:
            self._correct += 1
            self._result.setText("Doğru.")
        else:
            self._result.setText(f"Yanlış. Kabul edilen çeviri: {item.accepted[0]}")
        self._counter.setText(f"Doğru: {self._correct} / {self._asked}")
        return ok

    def reveal(self) -> None:
        item = self._current()
        if item is not None:
            self._result.setText(f"Çeviri: {item.accepted[0]}")

    def next_item(self) -> None:
        if self._practice and self._practice.translation:
            self._index = (self._index + 1) % len(self._practice.translation)
        self._show_item()

    @property
    def score(self) -> tuple[int, int]:
        return self._correct, self._asked
