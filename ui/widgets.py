"""Ortak arayüz bileşenleri: kart, etiket ve haftalık çubuk grafik."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QLayout, QVBoxLayout, QWidget

from ui.theme import DARK, Palette


def make_label(text: str, object_name: str | None = None, wrap: bool = True) -> QLabel:
    """Etiket üretir. Varsayılan olarak kaydırır: uzun metin kartı pencereden taşırmaz."""
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    label.setWordWrap(wrap)
    return label


class Card(QFrame):
    """Başlıklı kart. İçerik `add` ile eklenir."""

    def __init__(self, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(20, 18, 20, 18)
        self._layout.setSpacing(8)
        self._layout.addWidget(make_label(title, "CardTitle"))

    def add(self, item: QWidget | QLayout) -> None:
        if isinstance(item, QLayout):
            self._layout.addLayout(item)
        else:
            self._layout.addWidget(item)

    def add_stretch(self) -> None:
        self._layout.addStretch(1)


class WeeklyBarChart(QWidget):
    """Etiketli çubuk grafik. Tüm değerler sıfırsa boş durum metni gösterir."""

    LABEL_HEIGHT = 22
    TOP_PADDING = 8
    MIN_SCALE = 30  # dakika; düşük değerlerde çubuklar abartılı görünmesin

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._labels: tuple[str, ...] = ()
        self._values: tuple[int, ...] = ()
        self._bar = QColor(DARK.chart_bar)
        self._track = QColor(DARK.chart_track)
        self._text = QColor(DARK.text_muted)
        self.setMinimumHeight(180)

    def set_data(self, labels: Sequence[str], values: Sequence[int]) -> None:
        if len(labels) != len(values):
            raise ValueError("Etiket ve değer sayısı eşleşmiyor")
        self._labels = tuple(labels)
        self._values = tuple(max(0, int(v)) for v in values)
        self.update()

    def set_palette(self, palette: Palette) -> None:
        self._bar = QColor(palette.chart_bar)
        self._track = QColor(palette.chart_track)
        self._text = QColor(palette.text_muted)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt adı)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        width, height = self.width(), self.height()
        area_h = height - self.LABEL_HEIGHT - self.TOP_PADDING
        count = max(len(self._labels), 1)
        slot = width / count
        bar_w = min(36.0, slot * 0.5)
        scale = max(max(self._values, default=0), self.MIN_SCALE)

        has_data = any(self._values)
        for i, label in enumerate(self._labels):
            x = slot * i + (slot - bar_w) / 2
            value = self._values[i]
            if has_data:
                painter.setBrush(self._track)
                painter.drawRoundedRect(QRectF(x, self.TOP_PADDING, bar_w, area_h), 8, 8)
            if value > 0:
                bar_h = area_h * value / scale
                painter.setBrush(self._bar)
                painter.drawRoundedRect(
                    QRectF(x, self.TOP_PADDING + area_h - bar_h, bar_w, bar_h), 8, 8
                )
            painter.setPen(self._text)
            painter.drawText(
                QRectF(slot * i, height - self.LABEL_HEIGHT, slot, self.LABEL_HEIGHT),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
            painter.setPen(Qt.PenStyle.NoPen)

        if not has_data:
            painter.setPen(self._text)
            painter.drawText(
                QRectF(0, 0, width, height - self.LABEL_HEIGHT),
                Qt.AlignmentFlag.AlignCenter,
                "Henüz çalışma kaydı yok",
            )
        painter.end()
