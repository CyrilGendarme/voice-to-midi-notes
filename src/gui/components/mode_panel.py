from typing import Callable
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QRadioButton, QButtonGroup, QSlider
)
from PyQt6.QtCore import Qt

from config.settings import AppSettings


class ModePanel(QWidget):
    """Central control panel: mode selection + start/stop."""

    def __init__(
        self,
        settings: AppSettings,
        on_start: Callable,
        on_stop: Callable,
        parent=None,
    ):
        super().__init__(parent)
        self.settings = settings
        self._on_start = on_start
        self._on_stop = on_stop
        self._running = False
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Mode selector --
        mode_group = QGroupBox("Processing Mode")
        mode_layout = QVBoxLayout(mode_group)

        self._mode_btn_group = QButtonGroup(self)
        self.keyboard_radio = QRadioButton("🎹 Keyboard Notes  — voice pitch → MIDI notes")
        self.drum_radio = QRadioButton(
            "🥁 Drum Mode  — percussive sounds → kick / snare / hi-hat / crash"
        )
        self.keyboard_radio.setChecked(self.settings.mode == "keyboard")
        self.drum_radio.setChecked(self.settings.mode == "drum")
        self._mode_btn_group.addButton(self.keyboard_radio, 0)
        self._mode_btn_group.addButton(self.drum_radio, 1)
        self._mode_btn_group.idToggled.connect(self._on_mode_changed)
        mode_layout.addWidget(self.keyboard_radio)
        mode_layout.addWidget(self.drum_radio)
        layout.addWidget(mode_group)

        # -- Pitch detection sensitivity (confidence threshold) --
        sens_group = QGroupBox("Pitch Detection Sensitivity")
        sens_layout = QHBoxLayout(sens_group)
        sens_layout.addWidget(QLabel("Low"))
        self.sensitivity_slider = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity_slider.setRange(10, 90)
        self.sensitivity_slider.setValue(50)
        self.sensitivity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.sensitivity_slider.setTickInterval(10)
        sens_layout.addWidget(self.sensitivity_slider, stretch=1)
        sens_layout.addWidget(QLabel("High"))
        layout.addWidget(sens_group)

        # -- Start / Stop --
        ctrl_layout = QHBoxLayout()
        self.start_btn = QPushButton("▶  Start")
        self.start_btn.setMinimumHeight(44)
        self.start_btn.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold; font-size: 14px;")
        self.start_btn.clicked.connect(self._start)

        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setMinimumHeight(44)
        self.stop_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; font-size: 14px;")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop)

        ctrl_layout.addWidget(self.start_btn)
        ctrl_layout.addWidget(self.stop_btn)
        layout.addLayout(ctrl_layout)

        layout.addStretch()

    # ------------------------------------------------------------------

    def _on_mode_changed(self, btn_id: int, checked: bool):
        if checked:
            self.settings.mode = "keyboard" if btn_id == 0 else "drum"

    def _start(self):
        self._running = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self._on_start()

    def _stop(self):
        self._running = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._on_stop()

    @property
    def confidence_threshold(self) -> float:
        return self.sensitivity_slider.value() / 100.0
