import numpy as np
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor, QPainterPath
from qt_ui_kit.theme import FONT_BOLD, font
from src.gui import canvas_palette as cp


class WaveformWidget(QWidget):
    """Displays a scrolling real-time waveform."""

    def __init__(self, parent=None, width_samples: int = 2048, height: int = 80):
        super().__init__(parent)
        self.setMinimumHeight(height)
        self._buffer = np.zeros(width_samples)
        self._bg_color = QColor(cp.WAVE_BG)
        self._wave_color = QColor(cp.WAVE_LINE)

    def update_data(self, chunk: np.ndarray) -> None:
        n = len(chunk)
        self._buffer = np.roll(self._buffer, -n)
        self._buffer[-n:] = chunk
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        half_h = h / 2

        # Background
        painter.fillRect(0, 0, w, h, self._bg_color)

        # Centre line
        pen = QPen(QColor(cp.WAVE_CENTRE), 1)
        painter.setPen(pen)
        painter.drawLine(0, int(half_h), w, int(half_h))

        # Waveform
        pen = QPen(self._wave_color, 1.5)
        painter.setPen(pen)
        path = QPainterPath()
        n = len(self._buffer)
        for i, s in enumerate(self._buffer):
            x = i * w / n
            y = half_h - s * half_h * 0.9
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        painter.drawPath(path)


class PitchMeter(QWidget):
    """Shows the currently detected note name and confidence bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMaximumHeight(40)
        self._note = "--"
        self._freq = 0.0
        self._confidence = 0.0

    def update_pitch(self, note: str, freq: float, confidence: float) -> None:
        self._note = note
        self._freq = freq
        self._confidence = confidence
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor(cp.METER_BG))

        # Note name
        painter.setPen(QPen(QColor(cp.METER_TEXT)))
        note_font = font(FONT_BOLD)
        note_font.setPointSize(16)
        painter.setFont(note_font)
        painter.drawText(10, h - 8, f"{self._note}  {self._freq:.0f} Hz")

        # Confidence bar
        bar_x = 160
        bar_w = w - bar_x - 10
        bar_h = 12
        bar_y = (h - bar_h) // 2
        painter.fillRect(bar_x, bar_y, bar_w, bar_h, QColor(cp.METER_TRACK))
        conf_w = int(bar_w * self._confidence)
        color = QColor(cp.METER_GOOD) if self._confidence > 0.6 else QColor(cp.METER_WEAK)
        painter.fillRect(bar_x, bar_y, conf_w, bar_h, color)


class PitchVisualizer(QWidget):
    """Composite widget: waveform + pitch meter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.waveform = WaveformWidget(self)
        self.pitch_meter = PitchMeter(self)
        layout.addWidget(self.waveform)
        layout.addWidget(self.pitch_meter)

    def update_waveform(self, chunk: np.ndarray) -> None:
        self.waveform.update_data(chunk)

    def update_pitch(self, note: str, freq: float, confidence: float) -> None:
        self.pitch_meter.update_pitch(note, freq, confidence)
