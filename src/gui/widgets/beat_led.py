"""Small painted LED for beat / step indicators (kit candidate)."""

from __future__ import annotations

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from src.gui import canvas_palette as cp


class BeatLed(QWidget):
    """Square LED: off, or lit with an intensity in 0..1 (1 = brightest)."""

    def __init__(self, size: int = 22, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._level: float | None = None

    @property
    def level(self) -> float | None:
        return self._level

    def set_level(self, level: float | None) -> None:
        """None switches the LED off."""
        level = None if level is None else min(max(float(level), 0.0), 1.0)
        if level != self._level:
            self._level = level
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._level is None:
            painter.setPen(QPen(QColor(cp.LED_OFF), 1))
            painter.setBrush(QColor(cp.LED_OFF))
        else:
            painter.setPen(QPen(QColor(cp.LED_BORDER), 1))
            painter.setBrush(QColor(cp.mix(cp.LED_ON_DIM, cp.LED_ON, self._level)))
        painter.drawRoundedRect(rect, 3, 3)
